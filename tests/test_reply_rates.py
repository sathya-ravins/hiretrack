import uuid
from datetime import date, timedelta

import pytest

from hiretrack.reply_rates import MIN_SETTLED, Outcome, reply_rates, wilson_interval

TODAY = date(2026, 12, 11)
V1, V2 = uuid.uuid4(), uuid.uuid4()


def outcome(
    version: uuid.UUID,
    days_ago: int,
    reply_after: int | None = None,
    withdrawn_after: int | None = None,
) -> Outcome:
    applied = TODAY - timedelta(days=days_ago)
    return Outcome(
        cv_version_id=version,
        applied_on=applied,
        first_reply_on=None if reply_after is None else applied + timedelta(days=reply_after),
        withdrawn_on=None if withdrawn_after is None else applied + timedelta(days=withdrawn_after),
    )


def test_wilson_matches_a_published_value() -> None:
    # 8 of 10 at 95%, worked by hand from the formula: 0.490 to 0.943.
    low, high = wilson_interval(8, 10)
    assert low == pytest.approx(0.4902, abs=1e-3)
    assert high == pytest.approx(0.9433, abs=1e-3)


def test_wilson_is_not_zero_width_at_the_edges() -> None:
    low, high = wilson_interval(0, 12)
    assert low == 0.0
    assert high > 0.2


def test_wilson_needs_trials() -> None:
    with pytest.raises(ValueError, match="positive"):
        wilson_interval(0, 0)


def test_recent_silence_is_not_counted_as_no_reply() -> None:
    rates = reply_rates([outcome(V1, days_ago=5)], TODAY)
    assert (rates[0].sent, rates[0].settled) == (1, 0)


def test_late_reply_counts_as_no_reply_within_the_window() -> None:
    rates = reply_rates([outcome(V1, days_ago=60, reply_after=45)], TODAY)
    assert (rates[0].settled, rates[0].replied) == (1, 0)


def test_early_withdrawal_is_never_settled() -> None:
    rates = reply_rates([outcome(V1, days_ago=90, withdrawn_after=10)], TODAY)
    assert rates[0].settled == 0


def test_rate_is_withheld_below_the_minimum_sample() -> None:
    few = [outcome(V1, days_ago=40, reply_after=3) for _ in range(MIN_SETTLED - 1)]
    (rate,) = reply_rates(few, TODAY)
    assert rate.settled == MIN_SETTLED - 1
    assert rate.rate is None
    assert rate.low is None


def test_rates_per_version() -> None:
    v1 = [outcome(V1, 40, reply_after=7)] * 3 + [outcome(V1, 40)] * 7
    v2 = [outcome(V2, 40, reply_after=7)] * 6 + [outcome(V2, 40)] * 4
    by_version = {r.cv_version_id: r for r in reply_rates(v1 + v2, TODAY)}
    assert by_version[V1].rate == pytest.approx(0.3)
    assert by_version[V2].rate == pytest.approx(0.6)
    # Ten each: the intervals overlap, so the page must not call V2 the winner.
    v1_high, v2_low = by_version[V1].high, by_version[V2].low
    assert v1_high is not None
    assert v2_low is not None
    assert v1_high > v2_low
