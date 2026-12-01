"""Operational data quality and freshness checks run after every pipeline refresh.

Each check returns a ``CheckResult``. A check with status ``FAIL`` makes the
monitoring task (and therefore the job) fail, which triggers the job's e-mail
notification. ``WARN`` is reported and logged but does not fail the run.

Thresholds
----------
* Quarantine rate: share of newly ingested rows that failed a hard quality rule.
  Profiling found no structurally invalid rows in the source, so anything above
  ``QUARANTINE_RATE_THRESHOLD`` signals a real upstream problem.
* Freshness: the latest streaming arrival must reach Gold within
  ``FRESHNESS_TARGET_SECONDS`` (the PDF's 5-minute target).
"""

from dataclasses import dataclass

QUARANTINE_RATE_THRESHOLD = 0.01
FRESHNESS_TARGET_SECONDS = 300
PROBE_SESSION_PREFIX = "it-probe-"

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"


@dataclass(frozen=True)
class CheckResult:
    check: str
    status: str
    value: float | None
    threshold: float
    detail: str


def quarantine_rate_check(
    quarantined_rows: int, ingested_rows: int, threshold: float = QUARANTINE_RATE_THRESHOLD
) -> CheckResult:
    """Fail when more than ``threshold`` of newly ingested rows were quarantined."""
    if ingested_rows <= 0:
        return CheckResult(
            "quarantine_rate", PASS, None, threshold, "no new rows ingested in the window"
        )
    rate = quarantined_rows / ingested_rows
    status = FAIL if rate > threshold else PASS
    return CheckResult(
        "quarantine_rate",
        status,
        round(rate, 6),
        threshold,
        f"{quarantined_rows:,} of {ingested_rows:,} newly ingested rows quarantined",
    )


def freshness_check(
    latency_seconds: float | None,
    target_seconds: int = FRESHNESS_TARGET_SECONDS,
    fail_on_breach: bool = False,
) -> CheckResult:
    """Compare the latest streaming arrival's file-to-Gold latency with the target."""
    if latency_seconds is None:
        return CheckResult(
            "freshness", PASS, None, target_seconds, "no streaming arrival processed yet"
        )
    within = latency_seconds <= target_seconds
    status = PASS if within else (FAIL if fail_on_breach else WARN)
    return CheckResult(
        "freshness",
        status,
        float(latency_seconds),
        target_seconds,
        f"latest arrival reached Gold in {latency_seconds:,.0f}s (target {target_seconds}s)",
    )


def failed(results) -> list:
    return [r.check for r in results if r.status == FAIL]
