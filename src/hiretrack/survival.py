"""Ghosting forecast: how long companies take to reply, from the user's own history.

The question is "I have waited N days, will they still reply?". Averaging the days to
reply over applications that got one ignores every company that never replied and
every application still waiting, so it is biased short. Kaplan-Meier handles both:
an application with no reply yet is censored, meaning it contributes "no reply for at
least this many days" and nothing beyond.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from lifelines import KaplanMeierFitter

from hiretrack.models import REPLY_STAGES, CompanySize, Stage

# Below these counts the curve is mostly noise; the API says so instead of drawing it.
MIN_APPLICATIONS = 10
MIN_REPLIES = 5
FORECAST_HORIZON_DAYS = 30


@dataclass(frozen=True, slots=True)
class Wait:
    """One spell of waiting after reaching a stage."""

    days: int
    replied: bool
    size: CompanySize


@dataclass(frozen=True, slots=True)
class CurvePoint:
    day: int
    still_waiting: float
    low: float
    high: float


@dataclass(frozen=True, slots=True)
class Forecast:
    waited_days: int
    horizon_days: int
    reply_chance: float | None


@dataclass(frozen=True, slots=True)
class GhostingCurve:
    group: str
    applications: int
    replies: int
    median_days: float | None
    points: list[CurvePoint] | None
    forecast: Forecast | None
    reason: str | None


def waits_after(
    stage: Stage,
    history: Sequence[tuple[Stage, date]],
    size: CompanySize,
    today: date,
) -> Wait | None:
    """The wait that started when this application reached `stage`, if it did.

    After `applied`, the wait ends at the first reply of any kind. After a later
    stage it ends at the next event other than a withdrawal. A withdrawal, or
    reaching today with nothing, censors the wait.
    """
    position = next((i for i, (s, _) in enumerate(history) if s is stage), None)
    if position is None:
        return None
    started = history[position][1]
    # Position, not date: two events can share a day, and the history is in order.
    for s, on in history[position + 1 :]:
        if s is Stage.WITHDRAWN:
            return Wait((on - started).days, replied=False, size=size)
        if stage is Stage.APPLIED and s not in REPLY_STAGES:
            continue
        return Wait((on - started).days, replied=True, size=size)
    return Wait((today - started).days, replied=False, size=size)


def _finite(value: float) -> float | None:
    return value if math.isfinite(value) else None


def fit_curve(group: str, waits: Sequence[Wait], waited_days: int | None) -> GhostingCurve:
    replies = sum(w.replied for w in waits)
    if len(waits) < MIN_APPLICATIONS or replies < MIN_REPLIES:
        return GhostingCurve(
            group=group,
            applications=len(waits),
            replies=replies,
            median_days=None,
            points=None,
            forecast=None,
            reason=(
                f"needs at least {MIN_APPLICATIONS} applications and {MIN_REPLIES} replies; "
                f"has {len(waits)} and {replies}"
            ),
        )

    fitter = KaplanMeierFitter(alpha=0.05)
    fitter.fit([w.days for w in waits], event_observed=[w.replied for w in waits])
    curve = fitter.survival_function_.iloc[:, 0]
    interval = fitter.confidence_interval_survival_function_
    points = [
        CurvePoint(
            day=int(day),
            still_waiting=float(curve.loc[day]),
            low=float(interval.iloc[i, 0]),
            high=float(interval.iloc[i, 1]),
        )
        for i, day in enumerate(curve.index)
    ]

    forecast = None
    if waited_days is not None:
        chance = _reply_chance(fitter, waits, waited_days)
        forecast = Forecast(waited_days, FORECAST_HORIZON_DAYS, chance)

    return GhostingCurve(
        group=group,
        applications=len(waits),
        replies=replies,
        median_days=_finite(float(fitter.median_survival_time_)),
        points=points,
        forecast=forecast,
        reason=None,
    )


def _reply_chance(fitter: KaplanMeierFitter, waits: Sequence[Wait], waited: int) -> float | None:
    """P(reply within the horizon | no reply after `waited` days).

    Only answered when the data reaches that far: past the longest observed wait the
    Kaplan-Meier curve is flat by construction, which would read as "no chance".
    """
    end = waited + FORECAST_HORIZON_DAYS
    if end > max(w.days for w in waits):
        return None
    silent_now = float(fitter.predict(waited))
    if silent_now == 0.0:
        return None
    return 1.0 - float(fitter.predict(end)) / silent_now


def ghosting_curves(waits: Sequence[Wait], waited_days: int | None) -> list[GhostingCurve]:
    """One curve over everything, then one per company size that has any data."""
    curves = [fit_curve("all", waits, waited_days)]
    for size in CompanySize:
        subset = [w for w in waits if w.size is size]
        if subset:
            curves.append(fit_curve(size.value, subset, waited_days))
    return curves
