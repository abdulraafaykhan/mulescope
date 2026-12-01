"""Typed loader for the ``config/*.yaml`` files.

Section 10.2 of the build prompt keeps thresholds, weights, model names and
limits out of code. They live in YAML under ``config/`` and are loaded here with
``yaml.safe_load`` and validated into small, frozen Pydantic v2 models, so every
caller gets typed values instead of raw dictionaries.

One loader per file: ``llm.yaml`` (models in ``core/llm_config.py``),
``scoring.yaml`` and ``playbook.yaml`` (models in ``domain/policy/config.py``) and
``scenarios.yaml`` (a plain mapping for datagen), all through the same
:func:`load_yaml_model` helper. ``evals.yaml`` is loaded by ``core/evals_config.py``.

Called by the composition root (``backend/app/core/container.py``) and the
app factory at startup, and by the ``datagen`` and ``evals`` CLIs. Loading is
synchronous file I/O and is meant to run once at process start, before the
event loop serves requests.

Every failure (missing file, unreadable file, invalid YAML, schema mismatch)
raises :class:`~backend.app.core.errors.DependencyUnavailable` with a message
that names the file, so a misconfigured deployment fails fast and clearly.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from backend.app.core.errors import DependencyUnavailable
from backend.app.core.llm_config import LlmConfig
from backend.app.domain.policy.config import PlaybookConfig, ScoringConfig

__all__ = [
    "LLM_CONFIG_FILENAME",
    "load_llm_config",
    "load_playbook_config",
    "load_scenarios_config",
    "load_scoring_config",
    "load_yaml_model",
]

LLM_CONFIG_FILENAME = "llm.yaml"
"""File name of the LLM configuration inside the config directory."""


def load_yaml_model[ModelT: BaseModel](path: Path, model: type[ModelT]) -> ModelT:
    """Load one YAML file and validate it into ``model``.

    Args:
        path: Path to the YAML file.
        model: Pydantic model class the document must satisfy.

    Returns:
        The validated model instance.

    Raises:
        DependencyUnavailable: If the file is missing, unreadable, not valid
            YAML, not a mapping at the top level, or fails validation.
    """
    detail: dict[str, Any] = {"path": str(path)}
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise DependencyUnavailable(f"Config file not found: {path}", detail=detail) from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise DependencyUnavailable(
            f"Config file could not be read: {path} ({exc})", detail=detail
        ) from exc

    try:
        raw: Any = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise DependencyUnavailable(
            f"Config file is not valid YAML: {path} ({exc})", detail=detail
        ) from exc

    if not isinstance(raw, dict):
        raise DependencyUnavailable(
            f"Config file must contain a YAML mapping at the top level: {path}",
            detail=detail,
        )

    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        errors = [
            {"loc": ".".join(str(part) for part in err["loc"]), "msg": err["msg"]}
            for err in exc.errors()
        ]
        raise DependencyUnavailable(
            f"Config file failed validation: {path} ({exc.error_count()} error(s))",
            detail={**detail, "errors": errors},
        ) from exc


def load_scoring_config(config_dir: Path) -> ScoringConfig:
    """Load ``scoring.yaml`` (detector, metrics, signals, policy, typologies)."""
    return load_yaml_model(config_dir / "scoring.yaml", ScoringConfig)


def load_playbook_config(config_dir: Path) -> PlaybookConfig:
    """Load ``playbook.yaml`` (actions, rules, SLAs)."""
    return load_yaml_model(config_dir / "playbook.yaml", PlaybookConfig)


def load_scenarios_config(config_dir: Path) -> dict[str, Any]:
    """Load ``scenarios.yaml`` as a plain mapping (datagen parameters)."""
    path = config_dir / "scenarios.yaml"
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise DependencyUnavailable(f"Config file could not be loaded: {path}", detail={"path": str(path)}) from exc
    if not isinstance(raw, dict):
        raise DependencyUnavailable(f"Config file must be a mapping: {path}", detail={"path": str(path)})
    return raw


def load_llm_config(config_dir: Path) -> LlmConfig:
    """Load and validate ``llm.yaml`` from ``config_dir``.

    Args:
        config_dir: Directory holding the ``config/*.yaml`` files. Callers pass
            ``settings.config_dir``.

    Returns:
        The validated LLM configuration.

    Raises:
        DependencyUnavailable: If the file is missing or invalid.
    """
    return load_yaml_model(config_dir / LLM_CONFIG_FILENAME, LlmConfig)
