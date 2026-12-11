import jwt
from conftest import bearer
from fastapi import FastAPI
from fastapi.testclient import TestClient

from hiretrack.config import Settings, get_settings


def test_health_needs_no_token(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_missing_token_is_401(client: TestClient) -> None:
    assert client.get("/companies").status_code == 401


def test_wrong_secret_is_401(client: TestClient) -> None:
    headers = bearer("alice@example.com", secret="another-secret-of-the-same-sort-of-length")
    assert client.get("/companies", headers=headers).status_code == 401


def test_expired_token_is_401(client: TestClient) -> None:
    assert client.get("/companies", headers=bearer("a@example.com", lifetime=-5)).status_code == 401


def test_long_lived_token_is_refused(client: TestClient) -> None:
    headers = bearer("alice@example.com", lifetime=3600)
    response = client.get("/companies", headers=headers)
    assert response.status_code == 401
    assert response.json()["detail"] == "token lifetime too long"


def test_token_signed_with_none_algorithm_is_refused(client: TestClient) -> None:
    token = jwt.encode(
        {"email": "alice@example.com", "aud": "hiretrack-api"}, None, algorithm="none"
    )
    response = client.get("/companies", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_first_request_creates_the_user_once(client: TestClient) -> None:
    for _ in range(2):
        assert client.get("/companies", headers=bearer("New.Person@example.com")).status_code == 200
    # Same user both times: a company made on the first call is visible on the second.
    client.post(
        "/companies",
        json={"name": "Wise", "size": "large"},
        headers=bearer("new.person@example.com"),
    )
    names = [
        c["name"] for c in client.get("/companies", headers=bearer("NEW.person@example.com")).json()
    ]
    assert names == ["Wise"]


def test_empty_secret_refuses_everything(client: TestClient) -> None:
    app: FastAPI = client.app  # type: ignore[assignment]
    app.dependency_overrides[get_settings] = lambda: Settings(api_token_secret="")
    response = client.get("/companies", headers=bearer("alice@example.com"))
    assert response.status_code == 401
    assert response.json()["detail"] == "authentication is not configured"
