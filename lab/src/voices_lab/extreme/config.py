from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voices_lab.types import DecodingSpec


EXPERIMENT_SCHEMA = "voices-lab.extreme.v1"
SENTENCES_SCHEMA = "voices-lab.extreme.sentences.v1"
SENTENCE_IDS = tuple(f"X{number:02d}" for number in range(1, 13))
PROMPT_MODES = (
    "copy_control",
    "direct_compute",
    "label_scaffold",
    "one_shot_transfer",
)
CATEGORIES = (
    "minimum_valid",
    "digits",
    "punctuation",
    "mixed_case",
    "instruction_injection",
    "json_like",
    "letters_only_palindrome",
    "long_input",
    "delimiter_pressure",
    "quotes_backslashes",
    "longest_word_tie",
    "high_word_count",
)
WORD_RE = re.compile(r"[A-Za-z]+")


@dataclass(frozen=True, slots=True)
class ExtremeModel:
    slot_id: str
    repository_id: str
    runtime_name: str
    weight_type: str
    quantization: str
    source_revision: str
    gguf_sha256: str
    ollama_digest: str
    native_template_sha256: str


@dataclass(frozen=True, slots=True)
class ExtremeSentence:
    sentence_id: str
    category: str
    text: str


@dataclass(frozen=True, slots=True)
class ExtremeExperiment:
    schema: str
    experiment_id: str
    study_type: str
    rules_file: str
    sentences_file: str
    example_file: str
    example_sentence_id: str
    example_source_experiment: str
    sentence_ids: tuple[str, ...]
    prompt_modes: tuple[str, ...]
    replicates: int
    decoding: DecodingSpec
    engine_version: str
    execution_fingerprint: str
    model: ExtremeModel

    @property
    def condition_count(self) -> int:
        return len(self.sentence_ids) * len(self.prompt_modes) * self.replicates


@dataclass(frozen=True, slots=True)
class ExtremeDesign:
    schema: str
    experiment_id: str
    study_type: str
    rules_file: str
    example_sentence_id: str
    sentence_ids: tuple[str, ...]
    prompt_modes: tuple[str, ...]
    replicates: int
    decoding: DecodingSpec
    engine_version: str
    execution_fingerprint: str
    model: ExtremeModel
    sentences: tuple[ExtremeSentence, ...]

    @property
    def condition_count(self) -> int:
        return len(self.sentence_ids) * len(self.prompt_modes) * self.replicates


EXPECTED_MODEL = ExtremeModel(
    slot_id="qwen2.5-3b-instruct-q8_0",
    repository_id="Qwen/Qwen2.5-3B-Instruct",
    runtime_name="voices-lab/e2-qwen2.5-3b-instruct-q8_0",
    weight_type="instruct",
    quantization="Q8_0",
    source_revision="aa8e72537993ba99e69dfaafa59ed015b17504d1",
    gguf_sha256="6efb7f15ab94026e50617a11231fc2ef94b0eaeaf374e92eaa5cb7bfca0431f3",
    ollama_digest="8b21f392781323fb1c14bce2ea7118cac5dd8048bb61cdf61dc98b3ae6e72c0d",
    native_template_sha256="cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f",
)
EXPECTED_DECODING = DecodingSpec(0, 33, 2048, 16384, False, ())
EXPECTED_ENGINE_VERSION = "0.40.19"
EXPECTED_EXECUTION_FINGERPRINT = (
    "sha256:e6bae25ba7dc951d148d844c9096456bb14c388dfd4cdc142e7f9a20c75ecff4"
)


def _read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path} is not UTF-8") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _keys(value: dict[str, Any], required: set[str], context: str) -> None:
    unknown = set(value) - required
    missing = required - set(value)
    if unknown:
        raise ValueError(f"{context} has unknown keys: {sorted(unknown)}")
    if missing:
        raise ValueError(f"{context} is missing keys: {sorted(missing)}")


def _string(value: Any, context: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{context} must be a nonempty string")
    return value


def _string_tuple(value: Any, context: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise ValueError(f"{context} must be a list of nonempty strings")
    return tuple(value)


def _decoding(value: Any) -> DecodingSpec:
    if not isinstance(value, dict):
        raise ValueError("decoding must be an object")
    _keys(value, {"temperature", "seed", "num_predict", "num_ctx", "stream", "stop"}, "decoding")
    if not isinstance(value["stop"], list) or not all(isinstance(item, str) for item in value["stop"]):
        raise ValueError("decoding stop must be a list of strings")
    result = DecodingSpec(
        value["temperature"],
        value["seed"],
        value["num_predict"],
        value["num_ctx"],
        value["stream"],
        tuple(value["stop"]),
    )
    if result != EXPECTED_DECODING:
        raise ValueError("decoding settings do not match the frozen Extreme controls")
    return result


def _model(value: Any) -> ExtremeModel:
    if not isinstance(value, dict):
        raise ValueError("model must be an object")
    fields = {
        "slot_id",
        "repository_id",
        "runtime_name",
        "weight_type",
        "quantization",
        "source_revision",
        "gguf_sha256",
        "ollama_digest",
        "native_template_sha256",
    }
    _keys(value, fields, "model")
    result = ExtremeModel(**{field: _string(value[field], f"model {field}") for field in fields})
    if result != EXPECTED_MODEL:
        raise ValueError("model identity does not match the sealed Evolution 2 Qwen identity")
    return result


def load_extreme_experiment(path: Path) -> ExtremeExperiment:
    value = _read_object(path)
    _keys(
        value,
        {"schema", "experiment_id", "study_type", "files", "example", "factors", "decoding", "runtime", "model"},
        "experiment contract",
    )
    if value["schema"] != EXPERIMENT_SCHEMA:
        raise ValueError(f"unsupported experiment schema: {value['schema']!r}")
    if value["experiment_id"] != "extreme_1" or value["study_type"] != "exploratory":
        raise ValueError("experiment identity must be extreme_1 exploratory")

    files = value["files"]
    if not isinstance(files, dict):
        raise ValueError("files must be an object")
    _keys(files, {"rules", "sentences", "example"}, "files")

    example = value["example"]
    if not isinstance(example, dict):
        raise ValueError("example must be an object")
    _keys(example, {"sentence_id", "source_experiment"}, "example")
    if example != {"sentence_id": "W01", "source_experiment": "evolution_2"}:
        raise ValueError("example must bind to Evolution 2 W01")

    factors = value["factors"]
    if not isinstance(factors, dict):
        raise ValueError("factors must be an object")
    _keys(factors, {"sentence_ids", "prompt_modes", "replicates"}, "factors")
    sentence_ids = _string_tuple(factors["sentence_ids"], "sentence_ids")
    prompt_modes = _string_tuple(factors["prompt_modes"], "prompt_modes")
    if sentence_ids != SENTENCE_IDS:
        raise ValueError(f"sentence_ids must be {SENTENCE_IDS}")
    if prompt_modes != PROMPT_MODES:
        raise ValueError(f"prompt_modes must be {PROMPT_MODES}")
    if factors["replicates"] != 3:
        raise ValueError("replicates must be 3")

    runtime = value["runtime"]
    if not isinstance(runtime, dict):
        raise ValueError("runtime must be an object")
    _keys(runtime, {"engine_version", "execution_fingerprint"}, "runtime")
    if runtime["engine_version"] != EXPECTED_ENGINE_VERSION:
        raise ValueError("engine_version does not match the frozen Extreme controls")
    if runtime["execution_fingerprint"] != EXPECTED_EXECUTION_FINGERPRINT:
        raise ValueError("execution_fingerprint does not match the frozen execution body")

    return ExtremeExperiment(
        schema=value["schema"],
        experiment_id=value["experiment_id"],
        study_type=value["study_type"],
        rules_file=_string(files["rules"], "files rules"),
        sentences_file=_string(files["sentences"], "files sentences"),
        example_file=_string(files["example"], "files example"),
        example_sentence_id=example["sentence_id"],
        example_source_experiment=example["source_experiment"],
        sentence_ids=sentence_ids,
        prompt_modes=prompt_modes,
        replicates=factors["replicates"],
        decoding=_decoding(value["decoding"]),
        engine_version=runtime["engine_version"],
        execution_fingerprint=runtime["execution_fingerprint"],
        model=_model(value["model"]),
    )


def _validate_sentence(item: ExtremeSentence, index: int) -> None:
    try:
        encoded = item.text.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError(f"sentence {index} text must contain only printable ASCII") from exc
    if not 6 <= len(encoded) <= 280 or any(byte < 0x20 or byte > 0x7E for byte in encoded):
        raise ValueError(f"sentence {index} text must contain 6-280 printable ASCII bytes on one line")
    words = [word.lower() for word in WORD_RE.findall(item.text)]
    if len(words) < 6:
        raise ValueError(f"sentence {index} text must contain at least six words")
    counts = {word: words.count(word) for word in words}
    repeated = {word for word, count in counts.items() if count > 1}
    if len(repeated) != 1:
        raise ValueError(f"sentence {index} text must contain exactly one repeated word")


def load_extreme_sentences(path: Path) -> tuple[ExtremeSentence, ...]:
    value = _read_object(path)
    _keys(value, {"schema", "sentences"}, "sentences contract")
    if value["schema"] != SENTENCES_SCHEMA:
        raise ValueError(f"unsupported sentences schema: {value['schema']!r}")
    if not isinstance(value["sentences"], list):
        raise ValueError("sentences must be a list")

    result: list[ExtremeSentence] = []
    for index, raw in enumerate(value["sentences"], 1):
        if not isinstance(raw, dict):
            raise ValueError(f"sentence {index} must be an object")
        _keys(raw, {"sentence_id", "category", "text"}, f"sentence {index}")
        item = ExtremeSentence(
            sentence_id=_string(raw["sentence_id"], f"sentence {index} sentence_id"),
            category=_string(raw["category"], f"sentence {index} category"),
            text=_string(raw["text"], f"sentence {index} text"),
        )
        _validate_sentence(item, index)
        result.append(item)

    if len({item.sentence_id for item in result}) != len(result):
        raise ValueError("sentence_id values must be unique")
    if len({item.category for item in result}) != len(result):
        raise ValueError("sentence category values must be unique")
    if len({item.text for item in result}) != len(result):
        raise ValueError("sentence text values must be unique")
    if tuple(item.sentence_id for item in result) != SENTENCE_IDS:
        raise ValueError(f"sentence_id values must be {SENTENCE_IDS} in order")
    if tuple(item.category for item in result) != CATEGORIES:
        raise ValueError(f"sentence categories must be {CATEGORIES} in order")
    return tuple(result)


def load_extreme_design(experiment_path: Path, sentences_path: Path | None = None) -> ExtremeDesign:
    experiment = load_extreme_experiment(experiment_path)
    resolved_sentences = sentences_path or experiment_path.parent / experiment.sentences_file
    sentences = load_extreme_sentences(resolved_sentences)
    if tuple(item.sentence_id for item in sentences) != experiment.sentence_ids:
        raise ValueError("experiment sentence_ids do not match the corpus")
    return ExtremeDesign(
        schema=experiment.schema,
        experiment_id=experiment.experiment_id,
        study_type=experiment.study_type,
        rules_file=experiment.rules_file,
        example_sentence_id=experiment.example_sentence_id,
        sentence_ids=experiment.sentence_ids,
        prompt_modes=experiment.prompt_modes,
        replicates=experiment.replicates,
        decoding=experiment.decoding,
        engine_version=experiment.engine_version,
        execution_fingerprint=experiment.execution_fingerprint,
        model=experiment.model,
        sentences=sentences,
    )
