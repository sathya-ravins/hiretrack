"""Reply rate per CV version, with a Wilson score interval.

An application counts only once it is settled: either the company replied within
the window, or the window has passed. A CV sent last week with no reply yet is not a
failure, and counting it as one would make every new version look worse than the old.
"""

import math
import uuid
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

REPLY_WINDOW_DAYS = 30
# Below this many settled applications the interval is wider than any difference
# worth acting on, so no rate is shown.
MIN_SETTLED = 8
Z_95 = 1.959964


@dataclass(frozen=True, slots=True)
class Outcome:
    cv_version_id: uuid.UUID
    applied_on: date
    first_reply_on: date | None
    # The date the user withdrew, if they did so before any reply.
    withdrawn_on: date | None


@dataclass(frozen=True, slots=True)
class ReplyRate:
    cv_version_id: uuid.UUID
    sent: int
    settled: int
    replied: int
    rate: float | None
    low: float | None
    high: float | None


def wilson_interval(successes: int, trials: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval. Unlike p ± z·se it stays inside [0, 1] and is not
    zero-width when every trial succeeded or every one failed."""
    if trials <= 0:
        raise ValueError("trials must be positive")
    p = successes / trials
    denominator = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denominator
    margin = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def _settled_reply(outcome: Outcome, today: date) -> bool | None:
    """True or False once the outcome is known, None while still waiting."""
    if outcome.first_reply_on is not None:
        days = (outcome.first_reply_on - outcome.applied_on).days
        if days <= REPLY_WINDOW_DAYS:
            return True
    if (
        outcome.withdrawn_on is not None
        and (outcome.withdrawn_on - outcome.applied_on).days < REPLY_WINDOW_DAYS
    ):
        # Withdrawn inside the window: we never find out whether they would have replied.
        return None
    if (today - outcome.applied_on).days >= REPLY_WINDOW_DAYS:
        return False
    return None


def reply_rates(outcomes: Iterable[Outcome], today: date) -> list[ReplyRate]:
    sent: Counter[uuid.UUID] = Counter()
    settled: Counter[uuid.UUID] = Counter()
    replied: Counter[uuid.UUID] = Counter()
    for outcome in outcomes:
        version = outcome.cv_version_id
        sent[version] += 1
        known = _settled_reply(outcome, today)
        if known is not None:
            settled[version] += 1
            replied[version] += known

    rates = []
    for version in sent:
        n, k = settled[version], replied[version]
        if n < MIN_SETTLED:
            rates.append(ReplyRate(version, sent[version], n, k, None, None, None))
            continue
        low, high = wilson_interval(k, n)
        rates.append(ReplyRate(version, sent[version], n, k, k / n, low, high))
    return rates
