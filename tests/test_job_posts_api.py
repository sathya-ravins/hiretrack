from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from hiretrack.job_posts import ParsedJobPost, ParseError

Headers = dict[str, str]
DATA_POST = "Job title: Data Engineer\nPython, SQL and Airflow pipelines on AWS. £50k."


def _application(client: TestClient, user: Headers, company: str, role: str) -> dict[str, Any]:
    company_id = client.post(
        "/companies", json={"name": company, "size": "small"}, headers=user
    ).json()["id"]
    body = {"company_id": company_id, "role_title": role, "applied_on": "2026-11-02"}
    return client.post("/applications", json=body, headers=user).json()  # type: ignore[no-any-return]


def _attach(client: TestClient, user: Headers, application_id: str, text: str) -> Any:
    response = client.put(
        f"/applications/{application_id}/job-post", json={"text": text}, headers=user
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_parse_returns_fields_without_storing(client: TestClient, alice: Headers) -> None:
    response = client.post("/job-posts/parse", json={"text": DATA_POST}, headers=alice)
    body = response.json()
    assert body["parser"] == "rules"
    assert body["parsed"]["role_title"] == "Data Engineer"
    assert body["parsed"]["salary_min_gbp"] == 50_000


def test_attach_stores_text_and_parsed_fields(client: TestClient, alice: Headers) -> None:
    application = _application(client, alice, "Monzo", "Data engineer")
    detail = _attach(client, alice, application["id"], DATA_POST)
    assert detail["job_post"]["text"] == DATA_POST
    assert detail["job_post"]["parsed"]["skills"] == ["Python", "SQL", "Airflow", "AWS"]


def test_similar_applications_ranked_by_job_post(client: TestClient, alice: Headers) -> None:
    target = _application(client, alice, "Monzo", "Data engineer")
    close = _application(client, alice, "Wise", "Data engineer")
    far = _application(client, alice, "NHS Trust", "Nurse")
    no_post = _application(client, alice, "Arm", "Firmware engineer")
    _attach(client, alice, target["id"], DATA_POST)
    _attach(
        client,
        alice,
        close["id"],
        "Data Engineer role: Python and SQL pipelines with Airflow, AWS.",
    )
    _attach(client, alice, far["id"], "Registered nurse needed for a surgical ward in Leeds.")

    similar = client.get(f"/applications/{target['id']}/similar", headers=alice).json()

    assert [s["company"] for s in similar] == ["Wise", "NHS Trust"]
    assert similar[0]["similarity"] > similar[1]["similarity"]
    assert no_post["id"] not in {s["id"] for s in similar}


def test_similar_is_empty_without_a_job_post(client: TestClient, alice: Headers) -> None:
    application = _application(client, alice, "Monzo", "Data engineer")
    assert client.get(f"/applications/{application['id']}/similar", headers=alice).json() == []


def test_similar_never_returns_another_users_applications(
    client: TestClient, alice: Headers, bob: Headers
) -> None:
    alices = _application(client, alice, "Monzo", "Data engineer")
    bobs = _application(client, bob, "Monzo", "Data engineer")
    _attach(client, alice, alices["id"], DATA_POST)
    _attach(client, bob, bobs["id"], DATA_POST)
    assert client.get(f"/applications/{bobs['id']}/similar", headers=bob).json() == []


class BrokenParser:
    name = "ollama"

    def parse(self, text: str) -> ParsedJobPost:
        raise ParseError("model output did not match the schema")


@pytest.fixture
def broken_model(client: TestClient) -> TestClient:
    app: FastAPI = client.app  # type: ignore[assignment]
    app.state.job_post_parser = BrokenParser()
    return client


def test_model_failure_falls_back_to_rules(broken_model: TestClient, alice: Headers) -> None:
    body = broken_model.post("/job-posts/parse", json={"text": DATA_POST}, headers=alice).json()
    assert body["parser"] == "rules"
    assert "schema" in body["fallback_reason"]
    assert body["parsed"]["role_title"] == "Data Engineer"
