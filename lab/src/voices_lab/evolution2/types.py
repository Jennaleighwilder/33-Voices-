from __future__ import annotations

from dataclasses import dataclass

from voices_lab.types import DecodingSpec, HypothesisSpec


@dataclass(frozen=True, slots=True)
class SentenceSpecV2:
    sentence_id: str
    role: str
    text: str


@dataclass(frozen=True, slots=True)
class ModelSlotV2:
    slot_id: str
    family: str
    tier: str
    repository_id: str
    weight_type: str
    quantization: str
    runtime_name: str


@dataclass(frozen=True, slots=True)
class ExperimentSpecV2:
    schema: str
    experiment_id: str
    bridge_sentence_id: str
    bridge_sentence: str
    rules_v1_file: str
    rules_v2_file: str
    sentences_file: str
    stage_a_sentence_ids: tuple[str, ...]
    stage_a_prompt_modes: tuple[str, ...]
    stage_b_sentence_ids: tuple[str, ...]
    stage_b_prompt_modes: tuple[str, ...]
    replicates: int
    decoding: DecodingSpec
    models: tuple[ModelSlotV2, ...]
    hypotheses: tuple[HypothesisSpec, ...]
    selection_label_recall_min: float
    selection_exact_payload_min: float


@dataclass(frozen=True, slots=True)
class RunConditionV2:
    experiment_id: str
    stage: str
    model_slot_id: str
    sentence_id: str
    rule_catalog: str
    prompt_mode: str
    replicate: int


@dataclass(frozen=True, slots=True)
class ConditionReferenceV2:
    condition: RunConditionV2
    source_stage: str
    source_run_id: str
    receipt_sha256: str
    response_sha256: str
    score_sha256: str


@dataclass(frozen=True, slots=True)
class SelectionDecisionV2:
    family: str
    status: str
    selected_slot_id: str | None
    small_slot_id: str
    medium_slot_id: str
    label_recall_min: float
    exact_payload_min: float
    source_run_ids: tuple[str, ...]
    source_receipt_sha256: tuple[str, ...]
    source_response_sha256: tuple[str, ...]
    source_score_sha256: tuple[str, ...]
    reason: str
