from datetime import date, timedelta
from typing import Any

from fastapi.testclient import TestClient

Headers = dict[str, str]


def _cv(client: TestClient, user: Headers, label: str, body: str) -> dict[str, Any]:
    response = client.post("/cv-versions", json={"label": label, "body": body}, headers=user)
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


def _send(client: TestClient, user: Headers, cv_id: str, days_ago: int, reply: bool) -> None:
    company = client.post(
        "/companies",
        json={"name": f"Co {cv_id[:8]} {days_ago} {reply}", "size": "small"},
        headers=user,
    )
    assert company.status_code == 201, company.text
    company_id = company.json()["id"]
    applied = date.today() - timedelta(days=days_ago)
    created = client.post(
        "/applications",
        json={
            "company_id": company_id,
            "cv_version_id": cv_id,
            "role_title": "Data engineer",
            "applied_on": applied.isoformat(),
        },
        headers=user,
    ).json()
    if reply:
        client.post(
            f"/applications/{created['id']}/events",
            json={"stage": "rejected", "occurred_on": (applied + timedelta(days=4)).isoformat()},
            headers=user,
        )


def test_compare_returns_word_segments(client: TestClient, alice: Headers) -> None:
    v1 = _cv(client, alice, "v1", "Built pipelines in Airflow.")
    v2 = _cv(client, alice, "v2", "Built pipelines in Dagster.")
    response = client.get(
        "/cv-versions/compare", params={"base": v1["id"], "head": v2["id"]}, headers=alice
    )
    body = response.json()
    assert [(s["op"], s["text"]) for s in body["segments"]] == [
        ("equal", "Built pipelines in "),
        ("delete", "Airflow."),
        ("insert", "Dagster."),
    ]
    assert (body["words_added"], body["words_removed"]) == (1, 1)


def test_compare_with_another_users_version_is_404(
    client: TestClient, alice: Headers, bob: Headers
) -> None:
    alices = _cv(client, alice, "v1", "text")
    bobs = _cv(client, bob, "v1", "other")
    response = client.get(
        "/cv-versions/compare", params={"base": bobs["id"], "head": alices["id"]}, headers=bob
    )
    assert response.status_code == 404


def test_reply_rates_withhold_small_samples(client: TestClient, alice: Headers) -> None:
    v1 = _cv(client, alice, "v1", "one")
    v2 = _cv(client, alice, "v2", "two")
    for i in range(10):
        _send(client, alice, v1["id"], days_ago=40 + i, reply=i < 4)
    for i in range(3):
        _send(client, alice, v2["id"], days_ago=40 + i, reply=True)
    _send(client, alice, v2["id"], days_ago=3, reply=False)

    body = client.get("/cv-versions/reply-rates", headers=alice).json()
    assert body["window_days"] == 30
    first, second = body["versions"]
    assert first["cv_version"]["label"] == "v1"
    assert (first["sent"], first["settled"], first["replied"]) == (10, 10, 4)
    assert first["rate"] == 0.4
    assert first["low"] < 0.4 < first["high"]
    # Four sent, one still inside the window: three settled is under the minimum.
    assert (second["sent"], second["settled"], second["rate"]) == (4, 3, None)


def test_version_with_no_applications_is_listed_empty(client: TestClient, alice: Headers) -> None:
    _cv(client, alice, "draft", "text")
    (row,) = client.get("/cv-versions/reply-rates", headers=alice).json()["versions"]
    assert (row["sent"], row["rate"]) == (0, None)
