import re
from collections.abc import Callable
from typing import NamedTuple

from prompt_validator.core.contracts import (
    Category,
    Finding,
    GuardConfig,
    NormalizedText,
    Severity,
)


def is_cpf(cpf: str) -> bool:
    if len(cpf) != 11:
        return False

    if not cpf.isascii() or not cpf.isdecimal():
        return False

    if len(set(cpf)) == 1:
        return False

    return _dv_validator(cpf)


def confirms_cpf(candidate: str) -> bool:
    return is_cpf(candidate.replace(".", "").replace("-", ""))


def _calculate_dv(digits: str, initial_weight: int) -> int:
    total = 0

    for digit, weight in zip(digits, range(initial_weight, 1, -1)):
        total += int(digit) * weight

    total = total % 11

    if total < 2:
        return 0

    return 11 - total


def _dv_validator(cpf: str) -> bool:
    nine_digits = cpf[0:9]
    two_digits = cpf[-2:]

    dv1 = _calculate_dv(nine_digits, 10)

    cpf_ten = nine_digits + str(dv1)

    dv2 = _calculate_dv(cpf_ten, 11)

    return dv1 == int(two_digits[0]) and dv2 == int(two_digits[1])


_CPF_PATTERN = re.compile(
    r"\b(?:\d{3}\.\d{3}\.\d{3}-\d{2}|\d{11})\b",
    re.ASCII,
)

_EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    re.ASCII,
)


class PiiRuleSpec(NamedTuple):
    rule_id: str
    pattern: re.Pattern[str]
    matched_type: str
    second_stage: Callable[[str], bool] | None
    score: float
    severity: Severity


_SPECS: tuple[PiiRuleSpec, ...] = (
    PiiRuleSpec(
        rule_id="pii.cpf.v1",
        pattern=_CPF_PATTERN,
        matched_type="cpf",
        second_stage=confirms_cpf,
        score=1.0,
        severity=Severity.MEDIUM,
    ),
    PiiRuleSpec(
        rule_id="pii.email.v1",
        pattern=_EMAIL_PATTERN,
        matched_type="email",
        second_stage=None,
        score=0.6,
        severity=Severity.MEDIUM,
    ),
)


def _overlaps(a: Finding, b: Finding) -> bool:
    return a.start < b.end and b.start < a.end


def _beats(a: tuple[Finding, bool], b: tuple[Finding, bool]) -> bool:
    finding_a, validated_a = a
    finding_b, validated_b = b

    if validated_a != validated_b:
        return validated_a

    return (finding_a.end - finding_a.start) > (finding_b.end - finding_b.start)


def _resolve_overlaps(candidates: list[tuple[Finding, bool]]) -> list[Finding]:
    kept: list[tuple[Finding, bool]] = []

    for candidate in sorted(candidates, key=lambda c: c[0].start):
        discarded = False

        while kept and _overlaps(candidate[0], kept[-1][0]):
            if _beats(candidate, kept[-1]):
                kept.pop()
            else:
                # em empate _beats e False nos dois sentidos e vence o titular:
                # a ordem vem de _SPECS e do finditer, pela estabilidade do sorted
                discarded = True
                break

        if not discarded:
            kept.append(candidate)

    return [c[0] for c in kept]


class PiiDetector:
    name: str = "pii"

    def inspect(
        self, normalized_text: NormalizedText, config: GuardConfig
    ) -> list[Finding]:
        candidates: list[tuple[Finding, bool]] = []

        for spec in _SPECS:
            for match in spec.pattern.finditer(normalized_text.normalized):
                candidate = match.group()

                if spec.second_stage is not None and not spec.second_stage(candidate):
                    continue

                start, end = normalized_text.to_original_span(
                    match.start(), match.end()
                )

                candidates.append(
                    (
                        Finding(
                            rule_id=spec.rule_id,
                            category=Category.PII_DISCLOSURE,
                            severity=spec.severity,
                            start=start,
                            end=end,
                            matched_type=spec.matched_type,
                            score=spec.score,
                        ),
                        spec.second_stage is not None,
                    )
                )

        return _resolve_overlaps(candidates)
