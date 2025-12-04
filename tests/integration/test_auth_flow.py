import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.db import Base, get_db
from app.main import create_app
from app.models import RefreshToken

SQLALCHEMY_DATABASE_URL = "sqlite+pysqlite:///:memory:"

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}, future=True)
TestingSessionLocal = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, future=True
)


@pytest.fixture(scope="function")
def db_session():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    app = create_app()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_register_login_me_flow(client):
    email = "user@example.com"
    password = "StrongPass123"
    register_resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert register_resp.status_code == 201
    access_token = register_resp.json()["access_token"]

    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == email

    login_resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login_resp.status_code == 200
    assert login_resp.json()["refresh_token"]


def test_login_invalid_password(client):
    email = "user2@example.com"
    password = "StrongPass123"
    client.post("/api/v1/auth/register", json={"email": email, "password": password})

    login_resp = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong"})
    assert login_resp.status_code == 401


def test_refresh_flow(client, db_session):
    email = "user3@example.com"
    password = "StrongPass123"
    register_resp = client.post("/api/v1/auth/register", json={"email": email, "password": password})
    refresh_token = register_resp.json()["refresh_token"]

    refresh_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh_resp.status_code == 200
    new_refresh = refresh_resp.json()["refresh_token"]
    assert new_refresh != refresh_token

    old_token = db_session.query(RefreshToken).filter(RefreshToken.token == refresh_token).first()
    assert old_token is not None
    assert old_token.revoked is True
