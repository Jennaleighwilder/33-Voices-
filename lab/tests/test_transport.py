from __future__ import annotations

import unittest

from voices_lab.transport import ManagedSshTunnel, TunnelError


class FakeProcess:
    def __init__(self, poll_result=None):
        self.poll_result = poll_result
        self.terminated = False
        self.killed = False
        self.wait_calls = 0

    def poll(self):
        return self.poll_result

    def terminate(self):
        self.terminated = True

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        del timeout
        self.wait_calls += 1
        self.poll_result = 0
        return 0


class FakeConnection:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class ManagedSshTunnelTests(unittest.TestCase):
    def test_tunnel_uses_loopback_forwarding_required_ssh_guards_and_dynamic_port(self):
        process = FakeProcess()
        calls = []
        connection = FakeConnection()

        def popen(argv, **kwargs):
            calls.append((argv, kwargs))
            return process

        tunnel = ManagedSshTunnel(
            "runner@example.test",
            remote_port=11434,
            port_allocator=lambda: 43123,
            popen_factory=popen,
            connect=lambda address, timeout: connection,
        )

        with tunnel as active:
            self.assertIs(active, tunnel)
            self.assertEqual(43123, tunnel.local_port)
            self.assertEqual("http://127.0.0.1:43123", tunnel.base_url)

        argv, kwargs = calls[0]
        self.assertEqual("ssh", argv[0])
        self.assertIn("127.0.0.1:43123:127.0.0.1:11434", argv)
        self.assertIn("BatchMode=yes", argv)
        self.assertIn("ExitOnForwardFailure=yes", argv)
        self.assertNotIn("0.0.0.0", " ".join(argv))
        self.assertEqual("runner@example.test", argv[-1])
        self.assertTrue(kwargs["start_new_session"])
        self.assertTrue(connection.closed)
        self.assertTrue(process.terminated)
        self.assertEqual(1, process.wait_calls)

    def test_context_error_still_shuts_down_child(self):
        process = FakeProcess()
        tunnel = ManagedSshTunnel(
            "runner@example.test",
            port_allocator=lambda: 43124,
            popen_factory=lambda *_args, **_kwargs: process,
            connect=lambda _address, _timeout: FakeConnection(),
        )

        with self.assertRaisesRegex(RuntimeError, "body failed"):
            with tunnel:
                raise RuntimeError("body failed")

        self.assertTrue(process.terminated)
        self.assertEqual(1, process.wait_calls)

    def test_readiness_timeout_terminates_child(self):
        process = FakeProcess()

        def refuse(_address, _timeout):
            raise ConnectionRefusedError("not ready")

        tunnel = ManagedSshTunnel(
            "runner@example.test",
            readiness_timeout=0,
            port_allocator=lambda: 43125,
            popen_factory=lambda *_args, **_kwargs: process,
            connect=refuse,
            sleep=lambda _seconds: None,
        )

        with self.assertRaisesRegex(TunnelError, "ready"):
            tunnel.start()

        self.assertTrue(process.terminated)

    def test_startup_exception_never_echoes_private_key_material(self):
        secret = "-----BEGIN PRIVATE KEY----- highly-sensitive"

        def fail(*_args, **_kwargs):
            raise RuntimeError(secret)

        tunnel = ManagedSshTunnel(
            "runner@example.test",
            port_allocator=lambda: 43126,
            popen_factory=fail,
        )

        with self.assertRaises(TunnelError) as captured:
            tunnel.start()

        self.assertNotIn(secret, str(captured.exception))
        self.assertNotIn("PRIVATE KEY", repr(captured.exception))

    def test_close_kills_child_when_graceful_wait_times_out(self):
        class StubbornProcess(FakeProcess):
            def wait(self, timeout=None):
                self.wait_calls += 1
                if not self.killed:
                    raise TimeoutError("still running")
                self.poll_result = 0
                return 0

        process = StubbornProcess()
        tunnel = ManagedSshTunnel(
            "runner@example.test",
            port_allocator=lambda: 43127,
            popen_factory=lambda *_args, **_kwargs: process,
            connect=lambda _address, _timeout: FakeConnection(),
        )
        tunnel.start()

        tunnel.close()

        self.assertTrue(process.terminated)
        self.assertTrue(process.killed)
        self.assertEqual(2, process.wait_calls)


if __name__ == "__main__":
    unittest.main()
