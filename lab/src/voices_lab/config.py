from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .types import DecodingSpec, ExperimentSpec, HypothesisSpec, ModelSlot, RuleSpec


RULE_SCHEMA = "voices-lab.rules.v1"
EXPERIMENT_SCHEMA = "voices-lab.experiment.v1"
EXPECTED_WEIGHT_TYPES = ("base", "instruct")
EXPECTED_SIZES = ("135m", "360m", "1.7b")
EXPECTED_TASK_MODES = ("answers_present", "answers_withheld")
EXPECTED_ENVELOPES = ("raw", "instruction")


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
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{context} must be a list of strings")
    return tuple(value)


def load_rules(path: Path) -> tuple[RuleSpec, ...]:
    value = _read_object(path)
    _keys(value, {"schema", "rules"}, "rules contract")
    if value["schema"] != RULE_SCHEMA:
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
    return tuple(result)


def load_experiment(path: Path) -> ExperimentSpec:
    value = _read_object(path)
    _keys(
        value,
        {
            "schema",
            "experiment_id",
            "base_sentence",
            "rules_file",
            "factors",
            "decoding",
            "models",
            "hypotheses",
        },
        "experiment contract",
    )
    if value["schema"] != EXPERIMENT_SCHEMA:
        raise ValueError(f"unsupported experiment schema: {value['schema']!r}")

    base_sentence = _string(value["base_sentence"], "base_sentence")
    try:
        base_sentence.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("base_sentence must contain only ASCII bytes") from exc

    factors = value["factors"]
    if not isinstance(factors, dict):
        raise ValueError("factors must be an object")
    _keys(factors, {"weight_types", "sizes", "task_modes", "envelopes", "replicates"}, "factors")
    weight_types = _string_tuple(factors["weight_types"], "weight_types")
    sizes = _string_tuple(factors["sizes"], "sizes")
    task_modes = _string_tuple(factors["task_modes"], "task_modes")
    envelopes = _string_tuple(factors["envelopes"], "envelopes")
    if weight_types != EXPECTED_WEIGHT_TYPES:
        raise ValueError(f"weight_types must be {EXPECTED_WEIGHT_TYPES}")
    if sizes != EXPECTED_SIZES:
        raise ValueError(f"sizes must be {EXPECTED_SIZES}")
    if task_modes != EXPECTED_TASK_MODES:
        raise ValueError(f"task_modes must be {EXPECTED_TASK_MODES}")
    if envelopes != EXPECTED_ENVELOPES:
        raise ValueError(f"envelopes must be {EXPECTED_ENVELOPES}")
    if factors["replicates"] != 3:
        raise ValueError("replicates must be 3")

    decoding_value = value["decoding"]
    if not isinstance(decoding_value, dict):
        raise ValueError("decoding must be an object")
    _keys(decoding_value, {"temperature", "seed", "num_predict", "num_ctx", "stream", "stop"}, "decoding")
    decoding = DecodingSpec(
        temperature=decoding_value["temperature"],
        seed=decoding_value["seed"],
        num_predict=decoding_value["num_predict"],
        num_ctx=decoding_value["num_ctx"],
        stream=decoding_value["stream"],
        stop=tuple(decoding_value["stop"]),
    )
    if decoding != DecodingSpec(0, 33, 2048, 8192, False, ()):
        raise ValueError("decoding settings do not match Evolution 1")

    models_value = value["models"]
    if not isinstance(models_value, list):
        raise ValueError("models must be a list")
    models: list[ModelSlot] = []
    for index, item in enumerate(models_value, 1):
        if not isinstance(item, dict):
            raise ValueError(f"model {index} must be an object")
        _keys(item, {"slot_id", "family", "size", "weight_type", "quantization", "runtime_name"}, f"model {index}")
        models.append(
            ModelSlot(
                slot_id=_string(item["slot_id"], f"model {index} slot_id"),
                family=_string(item["family"], f"model {index} family"),
                size=_string(item["size"], f"model {index} size"),
                weight_type=_string(item["weight_type"], f"model {index} weight_type"),
                quantization=_string(item["quantization"], f"model {index} quantization"),
                runtime_name=_string(item["runtime_name"], f"model {index} runtime_name"),
            )
        )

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

    experiment = ExperimentSpec(
        schema=value["schema"],
        experiment_id=_string(value["experiment_id"], "experiment_id"),
        base_sentence=base_sentence,
        rules_file=_string(value["rules_file"], "rules_file"),
        weight_types=weight_types,
        sizes=sizes,
        task_modes=task_modes,
        envelopes=envelopes,
        replicates=factors["replicates"],
        decoding=decoding,
        models=tuple(models),
        hypotheses=tuple(hypotheses),
    )
    _validate_experiment_shape(experiment)
    return experiment


def _validate_experiment_shape(experiment: ExperimentSpec) -> None:
    expected_pairs = {(size, weight) for size in EXPECTED_SIZES for weight in EXPECTED_WEIGHT_TYPES}
    actual_pairs = {(model.size, model.weight_type) for model in experiment.models}
    if len(experiment.models) != 6 or actual_pairs != expected_pairs:
        raise ValueError("models must cover each size and weight_type exactly once")
    if len({model.slot_id for model in experiment.models}) != 6:
        raise ValueError("model slot_id values must be unique")
    if len({model.runtime_name for model in experiment.models}) != 6:
        raise ValueError("model runtime_name values must be unique")
    if any(model.family != "SmolLM2" for model in experiment.models):
        raise ValueError("every model family must be SmolLM2")
    if any(model.quantization != "Q8_0" for model in experiment.models):
        raise ValueError("every model quantization must be Q8_0")
    if tuple(item.hypothesis_id for item in experiment.hypotheses) != ("H1", "H2", "H3", "H4", "H5"):
        raise ValueError("hypotheses must be H1 through H5 in order")


def validate_contract(experiment: ExperimentSpec, rules: tuple[RuleSpec, ...]) -> None:
    labels = tuple(rule.label for rule in rules)
    if labels != tuple(range(1, 34)):
        raise ValueError("rules must contain labels 1 through 33 exactly once and in order")
    if len({rule.rule_id for rule in rules}) != 33:
        raise ValueError("rule_id values must be unique")
    _validate_experiment_shape(experiment)
