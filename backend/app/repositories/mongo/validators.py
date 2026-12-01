"""Public registry of ``$jsonSchema`` validators per collection.

Assembles the full validators (``validators_data``) and the baseline validators
defined here into one read-only mapping per database.
``bootstrap.ensure_collections`` reads ``OPERATIONAL_VALIDATORS`` and
``bootstrap.ensure_truth_collections`` reads ``TRUTH_VALIDATORS``.

Each baseline enforces only the ``_id`` type for its collection and a required
``date`` ``created_at``. It is tightened into a full validator (in
``validators_data``) when the collection's document shape is settled. The
truth-database ``ground_truth`` baseline is defined here too. Mutability flags
are not applied to baselines: ``updated_at`` / ``schema_version`` become
required when a full validator lands.

The checkpointer collections (``checkpoints``, ``checkpoint_writes``) are not
listed: ``MongoDBSaver`` owns them and our bootstrap never touches them.
"""

from collections.abc import Mapping
from types import MappingProxyType

from backend.app.domain.enums import IdPrefix
from backend.app.repositories.mongo.collection_names import OperationalCollection as Col
from backend.app.repositories.mongo.collection_names import TruthCollection
from backend.app.repositories.mongo.validators_common import (
    JsonSchema,
    document_validator,
    object_id,
    prefixed_string_id,
    string_id,
)
from backend.app.repositories.mongo.validators_data import DATA_VALIDATORS


def _baseline(id_schema: JsonSchema) -> JsonSchema:
    """Build a baseline validator: ``_id`` type plus required ``created_at``.

    Args:
        id_schema: Schema for ``_id``.

    Returns:
        A ``{"$jsonSchema": ...}`` validator document.
    """
    return document_validator(id_schema, mutable=False)


BASELINE_VALIDATORS: Mapping[str, JsonSchema] = MappingProxyType(
    {
        Col.USERS: _baseline(prefixed_string_id(IdPrefix.USER)),
        Col.CASES: _baseline(prefixed_string_id(IdPrefix.CASE)),
        Col.CASE_RUNS: _baseline(prefixed_string_id(IdPrefix.CASE_RUN)),
        Col.EVIDENCE: _baseline(prefixed_string_id(IdPrefix.EVIDENCE)),
        Col.REPORTS: _baseline(prefixed_string_id(IdPrefix.REPORT)),
        Col.ACTIONS: _baseline(prefixed_string_id(IdPrefix.ACTION)),
        Col.DECISIONS: _baseline(prefixed_string_id(IdPrefix.DECISION)),
        Col.NODE_EXECUTIONS: _baseline(object_id()),
        Col.AUDIT_LOGS: _baseline(object_id()),
        Col.LLM_CACHE: _baseline(string_id()),
        Col.LLM_CALLS: _baseline(object_id()),
        Col.EVAL_RUNS: _baseline(string_id()),
        Col.EVAL_RESULTS: _baseline(string_id()),
        Col.COUNTERS: _baseline(string_id()),
    }
)
"""Baseline operational validators keyed by collection name."""

TRUTH_BASELINE_VALIDATORS: Mapping[str, JsonSchema] = MappingProxyType(
    {TruthCollection.GROUND_TRUTH: _baseline(string_id())}
)
"""Baseline truth-database validators keyed by collection name."""


def _assemble(
    expected: frozenset[str], *parts: Mapping[str, JsonSchema]
) -> Mapping[str, JsonSchema]:
    """Merge validator mappings and check they cover exactly ``expected``.

    Args:
        expected: Collection names that must each have exactly one validator.
        *parts: Validator mappings to merge.

    Returns:
        A read-only mapping of collection name to validator document.

    Raises:
        ValueError: If a collection is defined twice, missing or unexpected.
    """
    merged: dict[str, JsonSchema] = {}
    for part in parts:
        duplicates = merged.keys() & part.keys()
        if duplicates:
            raise ValueError(f"Validator defined more than once: {sorted(duplicates)}")
        merged.update(part)
    if merged.keys() != expected:
        missing = sorted(expected - merged.keys())
        extra = sorted(merged.keys() - expected)
        raise ValueError(f"Validator coverage mismatch: missing={missing}, extra={extra}")
    return MappingProxyType(merged)


OPERATIONAL_VALIDATORS: Mapping[str, JsonSchema] = _assemble(
    frozenset(Col), DATA_VALIDATORS, BASELINE_VALIDATORS
)
"""Validator per operational ``mulescope`` collection."""

TRUTH_VALIDATORS: Mapping[str, JsonSchema] = _assemble(
    frozenset(TruthCollection), TRUTH_BASELINE_VALIDATORS
)
"""Validator per truth ``mulescope_truth`` collection (datagen only)."""
