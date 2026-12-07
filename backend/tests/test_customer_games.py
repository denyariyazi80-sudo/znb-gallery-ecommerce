import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    database_path = tmp_path / "znb-test.db"
    test_engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    main.Base.metadata.create_all(bind=test_engine)
    monkeypatch.setattr(main, "JWT_SECRET_KEY", "test-only-secret-key-for-znb-gallery")
    monkeypatch.setattr(main, "JWT_EXPIRE_MINUTES", 30)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[main.get_db] = override_get_db
    with TestClient(main.app) as test_client:
        yield test_client
    main.app.dependency_overrides.clear()
    test_engine.dispose()


def register(client):
    return client.post(
        "/api/customers/register",
        json={
            "username": "member_znb",
            "password": "password-aman-123",
            "full_name": "Member ZNB",
            "phone": "081234567890",
            "email": "member@example.test",
        },
    )


def auth_headers(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_customer_can_register_login_and_view_profile(client):
    response = register(client)
    assert response.status_code == 201
    assert response.json()["customer"]["username"] == "member_znb"

    login = client.post(
        "/api/customers/login",
        json={"username": "member_znb", "password": "password-aman-123"},
    )
    assert login.status_code == 200
    profile = client.get("/api/customers/me", headers=auth_headers(login))
    assert profile.status_code == 200
    assert profile.json()["full_name"] == "Member ZNB"


def test_customer_username_is_unique_and_password_is_verified(client):
    assert register(client).status_code == 201
    duplicate = register(client)
    assert duplicate.status_code == 409

    wrong_password = client.post(
        "/api/customers/login",
        json={"username": "member_znb", "password": "wrong-password"},
    )
    assert wrong_password.status_code == 401


def test_daily_checkin_awards_points_only_once(client):
    registration = register(client)
    headers = auth_headers(registration)

    first_claim = client.post("/api/games/daily-checkin", headers=headers)
    assert first_claim.status_code == 200
    assert first_claim.json()["points_awarded"] == 5
    assert first_claim.json()["balance"] == 5

    second_claim = client.post("/api/games/daily-checkin", headers=headers)
    assert second_claim.status_code == 409

    points = client.get("/api/customers/me/points", headers=headers)
    assert points.status_code == 200
    assert points.json()["balance"] == 5
