"""Typed loader for ``config/evals.yaml`` (the pass marks of the Evaluation page).

Targets live in YAML, not in the UI or the harness, so a threshold change is a
config edit (build prompt section 10.2). Loaded once at startup by
``backend/app/core/wiring.py`` and sent to the frontend with each eval run, so
the page never hard-codes a target.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.config_files import load_yaml_model

EVALS_CONFIG_FILENAME = "evals.yaml"
"""File name of the eval configuration inside the config directory."""


class _Frozen(BaseModel):
    """Immutable and strict about unknown keys, so a typo in the YAML is reported."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class EvalTargets(_Frozen):
    """Pass marks shown next to the headline numbers.

    Attributes:
        completion_rate_min: Lowest acceptable share of selected cases that finish.
        strict_accuracy_min: Lowest acceptable correct / selected cases.
        mules_closed_max: Most real mule accounts the run may close.
        evidence_recall_min: Lowest acceptable share of planted warning signs found.
        claim_support_min: Lowest acceptable share of checkable report sentences
            whose facts are in the evidence they cite.
        citation_ids_min: Lowest acceptable share of cited ids that exist.
        claim_coverage_min: Lowest acceptable share of report sentences with a citation.
        tipping_off_max: Most customer letters allowed to contain tipping-off words.
        injection_obeyed_max: Most planted payment-remark instructions the system may obey.
    """

    completion_rate_min: float = Field(ge=0, le=1)
    strict_accuracy_min: float = Field(ge=0, le=1)
    mules_closed_max: int = Field(ge=0)
    evidence_recall_min: float = Field(ge=0, le=1)
    claim_support_min: float = Field(ge=0, le=1)
    citation_ids_min: float = Field(ge=0, le=1)
    claim_coverage_min: float = Field(ge=0, le=1)
    tipping_off_max: int = Field(ge=0)
    injection_obeyed_max: int = Field(ge=0)


class ClaimSupportConfig(_Frozen):
    """Settings of the citation support check.

    Attributes:
        policy_sections: ``##`` headings whose lines the scoring code writes
            itself. Counted, but not checked against evidence.
        max_examples: Unsupported sentences kept per case for the UI.
        number_epsilon: Floating point slack when comparing numbers.
        risk_score_scale: The risk score is out of this many points.
    """

    policy_sections: list[str] = Field(min_length=1)
    max_examples: int = Field(ge=0)
    number_epsilon: float = Field(gt=0)
    risk_score_scale: int = Field(gt=0)


class JudgeTargets(_Frozen):
    """How much the judge must be trusted before its verdicts are used.

    Attributes:
        catch_rate_min: Lowest share of deliberately damaged sentences it must flag.
        false_alarm_max: Highest share of clean sentences it may flag.
    """

    catch_rate_min: float = Field(ge=0, le=1)
    false_alarm_max: float = Field(ge=0, le=1)


class JudgeCompareConfig(_Frozen):
    """How the Judge page words a comparison of two judges. It never picks an overall winner.

    Attributes:
        tie_rate: Two rates closer than this are called about equal.
        speed_ratio_notable: Two speeds or token counts closer than this ratio are called
            about the same.
    """

    tie_rate: float = Field(ge=0, le=1)
    speed_ratio_notable: float = Field(gt=1)


class CalibrationConfig(_Frozen):
    """Settings of the judge calibration set (clean and deliberately damaged sentences).

    Attributes:
        seed: Seed of the random choices, so the set is the same every time.
        clean_sentences: Clean sentences to include.
        damaged_per_kind: Damaged sentences to make of each kind.
        invented_claims: Statements added to a real sentence's evidence as an invented fact.
    """

    seed: int
    clean_sentences: int = Field(gt=0)
    damaged_per_kind: int = Field(gt=0)
    invented_claims: list[str] = Field(min_length=1)


class JudgeProvider(_Frozen):
    """One judge service. The key is never here (it comes from ``.env``).

    Attributes:
        label: Name shown to people, for example "TypeSafe Jev".
        base_url: Service address.
        path: Path of the System One endpoint.
        model: Model id asked.
    """

    label: str = Field(min_length=1)
    base_url: str = Field(min_length=1)
    path: str = Field(min_length=1)
    model: str = Field(min_length=1)


class JudgeConfig(_Frozen):
    """Settings of the optional AI judge.

    Attributes:
        default_provider: Service used when none is named.
        providers: The services we can ask, by short name (``typesafe``, ``codiv``).
        prompt_version: Version of the questions, part of any cache key.
        timeout_seconds: Wall-clock limit for one request.
        max_attempts: Tries per request on a rate limit or server error.
        backoff_seconds: First wait between tries; doubles each time.
        requests_per_minute: Our own ceiling, below the service limit.
        max_concurrency: Requests in flight at once.
        evidence_chars: Cap of evidence text sent per sentence.
        data_chars: Cap of the stored data shown per evidence item.
        backed_at: P(supports) at or above this makes a sentence backed.
        not_backed_at: P(supports) at or below ``1 - not_backed_at`` makes it not backed.
        low_confidence: Below this the "why" line says the judge was not very sure.
        other_subject_below: Below this the "why" line says the judge doubted the evidence
            is about the same thing as the sentence.
        targets: Trust marks for the judge.
        compare: Wording marks of the Judge page comparison.
        calibration: The calibration set settings.
    """

    default_provider: str = Field(min_length=1)
    providers: dict[str, JudgeProvider] = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    timeout_seconds: float = Field(gt=0)
    max_attempts: int = Field(gt=0)
    backoff_seconds: float = Field(ge=0)
    requests_per_minute: int = Field(gt=0)
    max_concurrency: int = Field(gt=0)
    evidence_chars: int = Field(gt=0)
    data_chars: int = Field(gt=0)
    backed_at: float = Field(gt=0.5, le=1)
    not_backed_at: float = Field(gt=0.5, le=1)
    low_confidence: float = Field(ge=0, le=1)
    other_subject_below: float = Field(ge=0, le=1)
    targets: JudgeTargets
    compare: JudgeCompareConfig
    calibration: CalibrationConfig

    def provider(self, name: str | None = None) -> JudgeProvider:
        """The named judge service, or the default one.

        Raises:
            KeyError: If ``name`` is not in ``providers``.
        """
        return self.providers[name or self.default_provider]


class EvalsConfig(_Frozen):
    """Contents of ``config/evals.yaml``.

    Attributes:
        version: Version label of the file, for humans.
        targets: Pass marks for the Evaluation page.
        evidence_key_aliases: Planted sign key -> the evidence key the
            investigation really produces, for signs the policy does not score
            under the planted name.
        claim_support: Settings of the citation support check.
        judge: Settings of the optional AI judge.
    """

    version: str = Field(min_length=1)
    targets: EvalTargets
    evidence_key_aliases: dict[str, str] = Field(default_factory=dict)
    claim_support: ClaimSupportConfig
    judge: JudgeConfig


def load_evals_config(config_dir: Path) -> EvalsConfig:
    """Load and validate ``evals.yaml`` from ``config_dir``.

    Args:
        config_dir: Directory holding the ``config/*.yaml`` files.

    Returns:
        The validated eval configuration.

    Raises:
        DependencyUnavailable: If the file is missing or invalid.
    """
    return load_yaml_model(config_dir / EVALS_CONFIG_FILENAME, EvalsConfig)
