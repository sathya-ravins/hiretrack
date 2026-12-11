from datetime import date, timedelta

from fastapi.testclient import TestClient

Headers = dict[str, str]


def _track(
    client: TestClient, user: Headers, name: str, size: str, days_ago: int, reply_after: int | None
) -> None:
    company = client.post("/companies", json={"name": name, "size": size}, headers=user).json()
    applied = date.today() - timedelta(days=days_ago)
    application = client.post(
        "/applications",
        json={"company_id": company["id"], "role_title": "Analyst", "applied_on": str(applied)},
        headers=user,
    ).json()
    if reply_after is not None:
        response = client.post(
            f"/applications/{application['id']}/events",
            json={"stage": "screening", "occurred_on": str(applied + timedelta(days=reply_after))},
            headers=user,
        )
        assert response.status_code == 201, response.text


def test_ghosting_curve_from_tracked_applications(client: TestClient, alice: Headers) -> None:
    for i, reply_after in enumerate([2, 4, 6, 9, 12, 20, None, None, None, None, None, None]):
        _track(client, alice, f"Small {i}", "small", days_ago=60, reply_after=reply_after)
    _track(client, alice, "Big", "large", days_ago=60, reply_after=3)

    response = client.get("/insights/ghosting", params={"waited_days": 10}, headers=alice)
    body = response.json()

    assert body["stage"] == "applied"
    overall, small, large = body["curves"]
    assert (overall["group"], overall["applications"], overall["replies"]) == ("all", 13, 7)
    assert overall["points"][0]["day"] == 0
    assert overall["forecast"]["waited_days"] == 10
    assert 0 < overall["forecast"]["reply_chance"] < 1
    assert small["applications"] == 12
    assert large["points"] is None
    assert "needs at least" in large["reason"]


def test_waiting_after_interview_uses_interview_history(client: TestClient, alice: Headers) -> None:
    _track(client, alice, "Monzo", "medium", days_ago=10, reply_after=None)
    body = client.get("/insights/ghosting", params={"stage": "interview"}, headers=alice).json()
    assert body["curves"][0]["applications"] == 0


def test_closing_stage_is_refused(client: TestClient, alice: Headers) -> None:
    response = client.get("/insights/ghosting", params={"stage": "offer"}, headers=alice)
    assert response.status_code == 422


def test_other_users_applications_do_not_count(
    client: TestClient, alice: Headers, bob: Headers
) -> None:
    _track(client, alice, "Monzo", "medium", days_ago=10, reply_after=2)
    body = client.get("/insights/ghosting", headers=bob).json()
    assert body["curves"][0]["applications"] == 0
