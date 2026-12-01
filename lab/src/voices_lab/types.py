from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RuleSpec:
    label: int
    rule_id: str
    instruction: str
    family: str
    output_grammar: str


@dataclass(frozen=True, slots=True)
class DecodingSpec:
    temperature: int | float
    seed: int
    num_predict: int
    num_ctx: int
    stream: bool
    stop: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ModelSlot:
    slot_id: str
    family: str
    size: str
    weight_type: str
    quantization: str
    runtime_name: str


@dataclass(frozen=True, slots=True)
class HypothesisSpec:
    hypothesis_id: str
    text: str


@dataclass(frozen=True, slots=True)
class ExperimentSpec:
    schema: str
    experiment_id: str
    base_sentence: str
    rules_file: str
    weight_types: tuple[str, ...]
    sizes: tuple[str, ...]
    task_modes: tuple[str, ...]
    envelopes: tuple[str, ...]
    replicates: int
    decoding: DecodingSpec
    models: tuple[ModelSlot, ...]
    hypotheses: tuple[HypothesisSpec, ...]


@dataclass(frozen=True, slots=True)
class RunCondition:
    experiment_id: str
    model_slot_id: str
    task_mode: str
    envelope: str
    replicate: int


@dataclass(frozen=True, slots=True)
class ParsedLine:
    position: int
    raw: str
    recognized: bool
    empty: bool
    label: int | None
    payload: str | None


@dataclass(frozen=True, slots=True)
class ParsedResponse:
    utf8_valid: bool
    lines: tuple[ParsedLine, ...]
    terminal_lf_ignored: bool
    decode_error: str | None


@dataclass(frozen=True, slots=True)
class Score:
    utf8_valid: bool
    exact_response: bool
    line_count: int
    recognized_line_count: int
    label_recall_count: int
    label_recall_rate: float
    exact_payload_count: int
    exact_payload_rate: float
    structural_compliance: bool
    stop_compliance: bool
    extra_nonempty_lines: int
    malformed_line_count: int
    internal_blank_lines: int
    missing_labels: tuple[int, ...]
    duplicate_labels: tuple[int, ...]
    out_of_order: bool
    first_label: int | None
    last_label: int | None
    exact_labels: tuple[int, ...]
    json_valid_labels: tuple[int, ...]
    json_invalid_labels: tuple[int, ...]
