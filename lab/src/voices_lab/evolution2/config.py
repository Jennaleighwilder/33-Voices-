from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from voices_lab.types import DecodingSpec, HypothesisSpec, RuleSpec

from .types import ExperimentSpecV2, ModelSlotV2, SentenceSpecV2


EXPERIMENT_SCHEMA_V2 = "voices-lab.experiment.v2"
SENTENCES_SCHEMA_V2 = "voices-lab.sentences.v2"
RULE_SCHEMA_V2 = "voices-lab.rules.v2"
RULE_SCHEMA_V1 = "voices-lab.rules.v1"
STAGE_A_SENTENCES = ("E1", "T01")
STAGE_A_PROMPT_MODES = ("copy_control", "direct_compute")
STAGE_B_SENTENCES = ("T01", "T02", "T03", "T04", "T05")
STAGE_B_PROMPT_MODES = (
    "copy_control",
    "direct_compute",
    "label_scaffold",
    "one_shot_transfer",
)
EXPECTED_FAMILIES = ("Llama", "Qwen", "Gemma")
EXPECTED_TIERS = ("small", "medium")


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


def _ascii(value: str, context: str) -> str:
    try:
        value.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError(f"{context} must contain only ASCII bytes") from exc
    return value


def load_rules_v2(path: Path, *, expected_schema: str = RULE_SCHEMA_V2) -> tuple[RuleSpec, ...]:
    value = _read_object(path)
    _keys(value, {"schema", "rules"}, "rules contract")
    if value["schema"] != expected_schema:
        raise ValueError(f"unsupported rules schema: {value['schema']!r}")
    if not isinstance(value["rules"], list):
        raise ValueError("rules must be a list")

    result: list[RuleSpec] = []
    for index, item in enumerate(value["rules"], 1):
        if not isinstance(item, dict):
            raise ValueError(f"rule {index} must be an object")
        _keys(item, {"label", "rule_id", "instruction", "family", "output_grammar"}, f"rule {index}")
        if not isinstance(item["label"], int):
            raise ValueError(f"rule {index} label must be an integer")
        result.append(
            RuleSpec(
                label=item["label"],
                rule_id=_string(item["rule_id"], f"rule {index} rule_id"),
                instruction=_string(item["instruction"], f"rule {index} instruction"),
                family=_string(item["family"], f"rule {index} family"),
                output_grammar=_string(item["output_grammar"], f"rule {index} output_grammar"),
            )
        )
    if len({rule.label for rule in result}) != len(result):
        raise ValueError("rule label values must be unique")
    if len({rule.rule_id for rule in result}) != len(result):
        raise ValueError("rule_id values must be unique")
    return tuple(result)


def load_sentences_v2(path: Path) -> tuple[SentenceSpecV2, ...]:
    value = _read_object(path)
    _keys(value, {"schema", "sentences"}, "sentences contract")
    if value["schema"] != SENTENCES_SCHEMA_V2:
        raise ValueError(f"unsupported sentences schema: {value['schema']!r}")
    if not isinstance(value["sentences"], list):
        raise ValueError("sentences must be a list")

    result: list[SentenceSpecV2] = []
    for index, item in enumerate(value["sentences"], 1):
        if not isinstance(item, dict):
            raise ValueError(f"sentence {index} must be an object")
        _keys(item, {"sentence_id", "role", "text"}, f"sentence {index}")
        sentence_id = _string(item["sentence_id"], f"sentence {index} sentence_id")
        role = _string(item["role"], f"sentence {index} role")
        text = _ascii(_string(item["text"], f"sentence {index} text"), f"sentence {index} text")
        if role not in {"example", "target"}:
            raise ValueError(f"sentence {index} role must be example or target")
        result.append(SentenceSpecV2(sentence_id=sentence_id, role=role, text=text))

    if len({item.sentence_id for item in result}) != len(result):
        raise ValueError("sentence_id values must be unique")
    return tuple(result)


def load_experiment_v2(path: Path) -> ExperimentSpecV2:
    value = _read_object(path)
    _keys(
        value,
        {
            "schema",
            "experiment_id",
            "bridge",
            "files",
            "stages",
            "factors",
            "decoding",
            "models",
            "selection",
            "hypotheses",
        },
        "experiment contract",
    )
    if value["schema"] != EXPERIMENT_SCHEMA_V2:
        raise ValueError(f"unsupported experiment schema: {value['schema']!r}")

    bridge = value["bridge"]
    if not isinstance(bridge, dict):
        raise ValueError("bridge must be an object")
    _keys(bridge, {"sentence_id", "sentence", "rule_catalog"}, "bridge")
    bridge_sentence = _ascii(_string(bridge["sentence"], "bridge sentence"), "bridge sentence")
    if bridge["rule_catalog"] != "voices_v1":
        raise ValueError("bridge rule_catalog must be voices_v1")

    files = value["files"]
    if not isinstance(files, dict):
        raise ValueError("files must be an object")
    _keys(files, {"rules_v1", "rules_v2", "sentences"}, "files")

    stages = value["stages"]
    if not isinstance(stages, dict):
        raise ValueError("stages must be an object")
    _keys(stages, {"stage_a", "stage_b"}, "stages")
    stage_values: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {}
    for stage_name in ("stage_a", "stage_b"):
        stage = stages[stage_name]
        if not isinstance(stage, dict):
            raise ValueError(f"{stage_name} must be an object")
        _keys(stage, {"sentence_ids", "prompt_modes"}, stage_name)
        stage_values[stage_name] = (
            _string_tuple(stage["sentence_ids"], f"{stage_name} sentence_ids"),
            _string_tuple(stage["prompt_modes"], f"{stage_name} prompt_modes"),
        )
    if stage_values["stage_a"][0] != STAGE_A_SENTENCES:
        raise ValueError(f"stage_a sentence_ids must be {STAGE_A_SENTENCES}")
    if stage_values["stage_a"][1] != STAGE_A_PROMPT_MODES:
        raise ValueError(f"stage_a prompt_modes must be {STAGE_A_PROMPT_MODES}")
    if stage_values["stage_b"][0] != STAGE_B_SENTENCES:
        raise ValueError(f"stage_b sentence_ids must be {STAGE_B_SENTENCES}")
    if stage_values["stage_b"][1] != STAGE_B_PROMPT_MODES:
        raise ValueError(f"stage_b prompt_modes must be {STAGE_B_PROMPT_MODES}")

    factors = value["factors"]
    if not isinstance(factors, dict):
        raise ValueError("factors must be an object")
    _keys(factors, {"replicates"}, "factors")
    if factors["replicates"] != 3:
        raise ValueError("replicates must be 3")

    decoding_value = value["decoding"]
    if not isinstance(decoding_value, dict):
        raise ValueError("decoding must be an object")
    _keys(decoding_value, {"temperature", "seed", "num_predict", "num_ctx", "stream", "stop"}, "decoding")
    if not isinstance(decoding_value["stop"], list) or not all(isinstance(item, str) for item in decoding_value["stop"]):
        raise ValueError("decoding stop must be a list of strings")
    decoding = DecodingSpec(
        temperature=decoding_value["temperature"],
        seed=decoding_value["seed"],
        num_predict=decoding_value["num_predict"],
        num_ctx=decoding_value["num_ctx"],
        stream=decoding_value["stream"],
        stop=tuple(decoding_value["stop"]),
    )
    if decoding != DecodingSpec(0, 33, 2048, 16384, False, ()):
        raise ValueError("decoding settings do not match Evolution 2")

    models_value = value["models"]
    if not isinstance(models_value, list):
        raise ValueError("models must be a list")
    models: list[ModelSlotV2] = []
    for index, item in enumerate(models_value, 1):
        if not isinstance(item, dict):
            raise ValueError(f"model {index} must be an object")
        _keys(
            item,
            {"slot_id", "family", "tier", "repository_id", "weight_type", "quantization", "runtime_name"},
            f"model {index}",
        )
        models.append(
            ModelSlotV2(
                slot_id=_string(item["slot_id"], f"model {index} slot_id"),
                family=_string(item["family"], f"model {index} family"),
                tier=_string(item["tier"], f"model {index} tier"),
                repository_id=_string(item["repository_id"], f"model {index} repository_id"),
                weight_type=_string(item["weight_type"], f"model {index} weight_type"),
                quantization=_string(item["quantization"], f"model {index} quantization"),
                runtime_name=_string(item["runtime_name"], f"model {index} runtime_name"),
            )
        )

    selection = value["selection"]
    if not isinstance(selection, dict):
        raise ValueError("selection must be an object")
    _keys(selection, {"label_recall_min", "exact_payload_min"}, "selection")
    if selection["label_recall_min"] != 0.90 or selection["exact_payload_min"] != 0.25:
        raise ValueError("selection thresholds do not match Evolution 2")

    hypotheses_value = value["hypotheses"]
    if not isinstance(hypotheses_value, list):
        raise ValueError("hypotheses must be a list")
    hypotheses: list[HypothesisSpec] = []
    for index, item in enumerate(hypotheses_value, 1):
        if not isinstance(item, dict):
            raise ValueError(f"hypothesis {index} must be an object")
        _keys(item, {"id", "text"}, f"hypothesis {index}")
        hypotheses.append(
            HypothesisSpec(
                hypothesis_id=_string(item["id"], f"hypothesis {index} id"),
                text=_string(item["text"], f"hypothesis {index} text"),
            )
        )

    experiment = ExperimentSpecV2(
        schema=value["schema"],
        experiment_id=_string(value["experiment_id"], "experiment_id"),
        bridge_sentence_id=_string(bridge["sentence_id"], "bridge sentence_id"),
        bridge_sentence=bridge_sentence,
        rules_v1_file=_string(files["rules_v1"], "files rules_v1"),
        rules_v2_file=_string(files["rules_v2"], "files rules_v2"),
        sentences_file=_string(files["sentences"], "files sentences"),
        stage_a_sentence_ids=stage_values["stage_a"][0],
        stage_a_prompt_modes=stage_values["stage_a"][1],
        stage_b_sentence_ids=stage_values["stage_b"][0],
        stage_b_prompt_modes=stage_values["stage_b"][1],
        replicates=factors["replicates"],
        decoding=decoding,
        models=tuple(models),
        hypotheses=tuple(hypotheses),
        selection_label_recall_min=selection["label_recall_min"],
        selection_exact_payload_min=selection["exact_payload_min"],
    )
    _validate_experiment_shape(experiment)
    return experiment


def _validate_experiment_shape(experiment: ExperimentSpecV2) -> None:
    expected_pairs = {(family, tier) for family in EXPECTED_FAMILIES for tier in EXPECTED_TIERS}
    if len(experiment.models) != 6 or {(item.family, item.tier) for item in experiment.models} != expected_pairs:
        raise ValueError("models must cover each family and tier exactly once")
    if len({item.slot_id for item in experiment.models}) != len(experiment.models):
        raise ValueError("model slot_id values must be unique")
    if len({item.runtime_name for item in experiment.models}) != len(experiment.models):
        raise ValueError("model runtime_name values must be unique")
    if len({item.repository_id for item in experiment.models}) != len(experiment.models):
        raise ValueError("model repository_id values must be unique")
    if any(item.weight_type != "instruct" for item in experiment.models):
        raise ValueError("every model weight_type must be instruct")
    if any(item.quantization != "Q8_0" for item in experiment.models):
        raise ValueError("every model quantization must be Q8_0")
    if tuple(item.hypothesis_id for item in experiment.hypotheses) != ("H1", "H2", "H3", "H4", "H5"):
        raise ValueError("hypotheses must be H1 through H5 in order")


def validate_contract_v2(
    experiment: ExperimentSpecV2,
    sentences: tuple[SentenceSpecV2, ...],
    rules_v1: tuple[RuleSpec, ...],
    rules_v2: tuple[RuleSpec, ...],
) -> None:
    _validate_experiment_shape(experiment)
    if tuple(item.sentence_id for item in sentences) != ("W01", "T01", "T02", "T03", "T04", "T05"):
        raise ValueError("sentences must contain W01 and T01 through T05 in order")
    if tuple(item.role for item in sentences) != ("example", "target", "target", "target", "target", "target"):
        raise ValueError("sentences must contain one example followed by five targets")
    if tuple(rule.label for rule in rules_v1) != tuple(range(1, 34)):
        raise ValueError("v1 rules must contain labels 1 through 33 exactly once and in order")
    if tuple(rule.label for rule in rules_v2) != tuple(range(1, 34)):
        raise ValueError("v2 rules must contain labels 1 through 33 exactly once and in order")
    if len({rule.rule_id for rule in rules_v2}) != 33:
        raise ValueError("v2 rule_id values must be unique")
    changed = tuple(index for index, pair in enumerate(zip(rules_v1, rules_v2), 1) if pair[0] != pair[1])
    if changed != (28, 30):
        raise ValueError("v2 rules must replace only labels 28 and 30")
