"""Unit tests for the operational monitoring checks."""

from ecommerce_analytics.monitoring import checks


def test_quarantine_rate_passes_below_threshold():
    result = checks.quarantine_rate_check(quarantined_rows=5, ingested_rows=10_000)
    assert result.status == checks.PASS
    assert result.value == 0.0005


def test_quarantine_rate_fails_above_threshold():
    result = checks.quarantine_rate_check(quarantined_rows=200, ingested_rows=10_000)
    assert result.status == checks.FAIL
    assert checks.failed([result]) == ["quarantine_rate"]


def test_quarantine_rate_without_new_rows_passes():
    result = checks.quarantine_rate_check(quarantined_rows=0, ingested_rows=0)
    assert result.status == checks.PASS
    assert result.value is None


def test_freshness_within_target():
    assert checks.freshness_check(120).status == checks.PASS


def test_freshness_breach_warns_by_default_and_fails_when_enforced():
    assert checks.freshness_check(301).status == checks.WARN
    assert checks.freshness_check(301, fail_on_breach=True).status == checks.FAIL


def test_freshness_without_arrivals_passes():
    assert checks.freshness_check(None).status == checks.PASS
