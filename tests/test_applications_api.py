from typing import Any

import pytest
from fastapi.testclient import TestClient

Headers = dict[str, str]


def _company(client: TestClient, user: Headers, name: str = "Monzo") -> dict[str, Any]:
    response = client.post("/companies", json={"name": name, "size": "medium"}, headers=user)
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


def _application(
    client: TestClient, user: Headers, applied_on: str = "2026-11-02", **extra: Any
) -> dict[str, Any]:
    company = _company(client, user, extra.pop("company", "Monzo"))
    body = {"company_id": company["id"], "role_title": "Data engineer", "applied_on": applied_on}
    response = client.post("/applications", json=body | extra, headers=user)
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


def test_duplicate_company_name_is_409_ignoring_case(client: TestClient, alice: Headers) -> None:
    _company(client, alice, "Monzo")
    response = client.post("/companies", json={"name": "monzo ", "size": "small"}, headers=alice)
    assert response.status_code == 409


def test_companies_are_listed_by_name(client: TestClient, alice: Headers) -> None:
    for name in ("wise", "Arm", "Monzo"):
        _company(client, alice, name)
    names = [c["name"] for c in client.get("/companies", headers=alice).json()]
    assert names == ["Arm", "Monzo", "wise"]


def test_new_application_starts_at_applied(client: TestClient, alice: Headers) -> None:
    application = _application(client, alice)
    assert application["stage"] == "applied"
    assert application["stage_on"] == "2026-11-02"
    assert [e["stage"] for e in application["events"]] == ["applied"]


def test_stage_events_move_the_board(client: TestClient, alice: Headers) -> None:
    application = _application(client, alice)
    url = f"/applications/{application['id']}/events"
    client.post(url, json={"stage": "screening", "occurred_on": "2026-11-09"}, headers=alice)
    client.post(url, json={"stage": "interview", "occurred_on": "2026-11-16"}, headers=alice)

    listed = client.get("/applications", headers=alice).json()
    assert [(a["stage"], a["stage_on"]) for a in listed] == [("interview", "2026-11-16")]


@pytest.mark.parametrize(
    ("event", "status", "detail"),
    [
        ({"stage": "applied", "occurred_on": "2026-11-05"}, 422, "created with the application"),
        ({"stage": "screening", "occurred_on": "2026-11-01"}, 422, "before the application"),
    ],
)
def test_invalid_stage_events_are_refused(
    client: TestClient, alice: Headers, event: dict[str, str], status: int, detail: str
) -> None:
    application = _application(client, alice)
    response = client.post(f"/applications/{application['id']}/events", json=event, headers=alice)
    assert response.status_code == status
    assert detail in response.json()["detail"]


def test_events_cannot_go_back_in_time(client: TestClient, alice: Headers) -> None:
    application = _application(client, alice)
    url = f"/applications/{application['id']}/events"
    client.post(url, json={"stage": "interview", "occurred_on": "2026-11-20"}, headers=alice)
    response = client.post(url, json={"stage": "offer", "occurred_on": "2026-11-10"}, headers=alice)
    assert response.status_code == 422


def test_closed_application_takes_no_more_events(client: TestClient, alice: Headers) -> None:
    application = _application(client, alice)
    url = f"/applications/{application['id']}/events"
    client.post(url, json={"stage": "rejected", "occurred_on": "2026-11-12"}, headers=alice)
    response = client.post(
        url, json={"stage": "interview", "occurred_on": "2026-11-13"}, headers=alice
    )
    assert response.status_code == 409


def test_patch_and_delete(client: TestClient, alice: Headers) -> None:
    application = _application(client, alice)
    url = f"/applications/{application['id']}"
    patched = client.patch(url, json={"role_title": "Analytics engineer"}, headers=alice).json()
    assert patched["role_title"] == "Analytics engineer"
    assert patched["source"] is None

    assert client.delete(url, headers=alice).status_code == 204
    assert client.get(url, headers=alice).status_code == 404


def test_cv_version_must_exist(client: TestClient, alice: Headers) -> None:
    company = _company(client, alice)
    body = {
        "company_id": company["id"],
        "cv_version_id": "00000000-0000-0000-0000-000000000001",
        "role_title": "Data engineer",
        "applied_on": "2026-11-02",
    }
    assert client.post("/applications", json=body, headers=alice).status_code == 422


def test_cv_versions_round_trip(client: TestClient, alice: Headers) -> None:
    created = client.post(
        "/cv-versions", json={"label": "v1", "body": "Python, SQL"}, headers=alice
    ).json()
    assert (
        client.post(
            "/cv-versions", json={"label": "v1", "body": "again"}, headers=alice
        ).status_code
        == 409
    )
    listed = client.get("/cv-versions", headers=alice).json()
    assert [v["label"] for v in listed] == ["v1"]
    assert "body" not in listed[0]
    assert (
        client.get(f"/cv-versions/{created['id']}", headers=alice).json()["body"] == "Python, SQL"
    )

    application = _application(client, alice, cv_version_id=created["id"])
    assert application["cv_version_id"] == created["id"]


class TestAnotherUsersData:
    """Every route answers 404 or 422 for another user's ids, as if they did not exist."""

    def test_reads_and_writes(self, client: TestClient, alice: Headers, bob: Headers) -> None:
        application = _application(client, alice)
        url = f"/applications/{application['id']}"

        assert client.get("/applications", headers=bob).json() == []
        assert client.get(url, headers=bob).status_code == 404
        assert client.patch(url, json={"role_title": "x"}, headers=bob).status_code == 404
        assert client.delete(url, headers=bob).status_code == 404
        event = {"stage": "offer", "occurred_on": "2026-11-20"}
        assert client.post(f"{url}/events", json=event, headers=bob).status_code == 404
        assert client.get(url, headers=alice).json()["stage"] == "applied"

    def test_cannot_attach_to_another_users_company_or_cv(
        self, client: TestClient, alice: Headers, bob: Headers
    ) -> None:
        alices_company = _company(client, alice)
        alices_cv = client.post(
            "/cv-versions", json={"label": "v1", "body": "text"}, headers=alice
        ).json()
        assert client.get(f"/cv-versions/{alices_cv['id']}", headers=bob).status_code == 404

        body = {"company_id": alices_company["id"], "role_title": "x", "applied_on": "2026-11-02"}
        assert client.post("/applications", json=body, headers=bob).status_code == 422

        bobs = _application(client, bob, company="Wise")
        response = client.patch(
            f"/applications/{bobs['id']}", json={"cv_version_id": alices_cv["id"]}, headers=bob
        )
        assert response.status_code == 422
