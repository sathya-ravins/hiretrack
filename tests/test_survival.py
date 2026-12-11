from datetime import date, timedelta

import pytest

from hiretrack.models import CompanySize, Stage
from hiretrack.survival import (
    FORECAST_HORIZON_DAYS,
    Wait,
    fit_curve,
    ghosting_curves,
    waits_after,
)

TODAY = date(2026, 12, 11)
D0 = date(2026, 11, 1)
SMALL = CompanySize.SMALL


def day(n: int) -> date:
    return D0 + timedelta(days=n)


class TestWaitsAfter:
    def test_first_reply_ends_the_wait_after_applying(self) -> None:
        history = [(Stage.APPLIED, day(0)), (Stage.REJECTED, day(9))]
        assert waits_after(Stage.APPLIED, history, SMALL, TODAY) == Wait(9, True, SMALL)

    def test_no_reply_is_censored_at_today(self) -> None:
        history = [(Stage.APPLIED, day(0))]
        assert waits_after(Stage.APPLIED, history, SMALL, TODAY) == Wait(40, False, SMALL)

    def test_withdrawal_censors(self) -> None:
        history = [(Stage.APPLIED, day(0)), (Stage.WITHDRAWN, day(5))]
        assert waits_after(Stage.APPLIED, history, SMALL, TODAY) == Wait(5, False, SMALL)

    def test_wait_after_interview_ends_at_the_next_event(self) -> None:
        history = [
            (Stage.APPLIED, day(0)),
            (Stage.INTERVIEW, day(3)),
            (Stage.OFFER, day(17)),
        ]
        assert waits_after(Stage.INTERVIEW, history, SMALL, TODAY) == Wait(14, True, SMALL)

    def test_same_day_events_are_read_in_order(self) -> None:
        history = [(Stage.APPLIED, day(0)), (Stage.SCREENING, day(0))]
        assert waits_after(Stage.SCREENING, history, SMALL, TODAY) == Wait(40, False, SMALL)

    def test_stage_never_reached(self) -> None:
        assert waits_after(Stage.INTERVIEW, [(Stage.APPLIED, day(0))], SMALL, TODAY) is None


def _waits(days: list[int], replied: list[int]) -> list[Wait]:
    return [Wait(d, bool(r), SMALL) for d, r in zip(days, replied, strict=True)]


def test_kaplan_meier_matches_the_product_limit_by_hand() -> None:
    waits = _waits([2, 3, 3, 5, 7, 8, 10, 12, 15, 20], [1, 1, 0, 1, 0, 1, 0, 1, 0, 0])
    curve = fit_curve("all", waits, waited_days=None)
    assert curve.points is not None
    by_day = {p.day: p.still_waiting for p in curve.points}
    # S(t) = product of (1 - replies / at risk) over reply days up to t.
    assert by_day[2] == pytest.approx(9 / 10)
    assert by_day[3] == pytest.approx(9 / 10 * 8 / 9)
    assert by_day[5] == pytest.approx(9 / 10 * 8 / 9 * 6 / 7)
    assert by_day[8] == pytest.approx(9 / 10 * 8 / 9 * 6 / 7 * 4 / 5)
    assert by_day[12] == pytest.approx(9 / 10 * 8 / 9 * 6 / 7 * 4 / 5 * 2 / 3)
    assert curve.median_days == 12
    assert all(p.low <= p.still_waiting <= p.high for p in curve.points)


def test_small_samples_get_a_reason_not_a_curve() -> None:
    waits = _waits([2, 3, 4, 5, 6, 7, 8, 9, 10, 11], [1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
    curve = fit_curve("all", waits, waited_days=7)
    assert curve.points is None
    assert curve.forecast is None
    assert curve.reason == "needs at least 10 applications and 5 replies; has 10 and 4"


def test_forecast_is_conditional_on_the_wait_so_far() -> None:
    days = [1, 2, 3, 4, 5, 10, 20, 30, 50, 60, 70, 80]
    waits = _waits(days, [1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0])
    curve = fit_curve("all", waits, waited_days=7)
    assert curve.forecast is not None
    # Silent at day 7: 7 of 12 still waiting. By day 37, 5 of those 7 still are.
    # The two replies (days 10 and 20) come from 7 at risk, then 6.
    s7 = 7 / 12
    s37 = s7 * (6 / 7) * (5 / 6)
    assert curve.forecast.reply_chance == pytest.approx(1 - s37 / s7)
    assert curve.forecast.horizon_days == FORECAST_HORIZON_DAYS


def test_forecast_beyond_the_data_is_withheld() -> None:
    waits = _waits([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [1] * 5 + [0] * 5)
    curve = fit_curve("all", waits, waited_days=0)
    assert curve.forecast is not None
    assert curve.forecast.reply_chance is None


def test_one_curve_overall_and_one_per_size_with_data() -> None:
    waits = _waits(list(range(1, 11)), [1] * 6 + [0] * 4)
    waits.append(Wait(4, True, CompanySize.LARGE))
    groups = [c.group for c in ghosting_curves(waits, waited_days=None)]
    assert groups == ["all", "small", "large"]
