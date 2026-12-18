import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from database import get_db
from models import Base


@pytest.fixture
def client():

    test_engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    with test_engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(connection)

    TestSession = sessionmaker(bind=test_engine)

    def override_get_db():
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.pop(get_db, None)
        test_engine.dispose()


PASSWORD = "TaskTestPassword123!"


def register_and_login(client, username):

    response = client.post(
        "/register",
        json={
            "username": username,
            "password": PASSWORD
        }
    )

    assert response.status_code == 201

    response = client.post(
        "/login",
        data={
            "username": username,
            "password": PASSWORD
        }
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }


def test_home_and_health(client):

    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200


def test_authentication(client):

    headers = register_and_login(client, "shiva")

    response = client.get("/me", headers=headers)

    assert response.status_code == 200
    assert response.json()["username"] == "shiva"

    duplicate = client.post(
        "/register",
        json={
            "username": "shiva",
            "password": PASSWORD
        }
    )

    assert duplicate.status_code == 409

    wrong_login = client.post(
        "/login",
        data={
            "username": "shiva",
            "password": "wrong"
        }
    )

    assert wrong_login.status_code == 401
    assert client.get("/me").status_code == 401


def test_tasks_and_pagination(client):

    shiva = register_and_login(client, "shiva")
    reza = register_and_login(client, "reza")

    response = client.post(
        "/tasks",
        headers=shiva,
        json={"title": "Study Python"}
    )

    assert response.status_code == 201

    task_id = response.json()["id"]

    response = client.post(
        "/tasks",
        headers=shiva,
        json={"title": "Study SQL"}
    )

    assert response.status_code == 201

    response = client.get(
        "/tasks?page=1&limit=1",
        headers=shiva
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["pages"] == 2
    assert len(response.json()["items"]) == 1

    assert client.get(
        "/tasks?limit=101",
        headers=shiva
    ).status_code == 422

    assert client.get(
        "/tasks",
        headers=reza
    ).json()["items"] == []

    assert client.get(
        f"/tasks/{task_id}",
        headers=shiva
    ).status_code == 200

    assert client.get(
        f"/tasks/{task_id}",
        headers=reza
    ).status_code == 404

    assert client.put(
        f"/tasks/{task_id}",
        headers=reza,
        json={"title": "Changed", "done": True}
    ).status_code == 404

    assert client.delete(
        f"/tasks/{task_id}",
        headers=reza
    ).status_code == 404

    response = client.put(
        f"/tasks/{task_id}",
        headers=shiva,
        json={"title": "Study AI", "done": True}
    )

    assert response.status_code == 200
    assert response.json()["done"] is True

    assert client.delete(
        f"/tasks/{task_id}",
        headers=shiva
    ).status_code == 200

    assert client.get(
        f"/tasks/{task_id}",
        headers=shiva
    ).status_code == 404

    assert client.get("/tasks").status_code == 401


def test_attachments(client):

    shiva = register_and_login(client, "shiva")
    reza = register_and_login(client, "reza")

    response = client.post(
        "/tasks",
        headers=shiva,
        json={"title": "Homework"}
    )

    assert response.status_code == 201

    task_id = response.json()["id"]

    url = f"/tasks/{task_id}/attachments"

    response = client.post(
        url,
        headers=shiva,
        files={
            "file": ("notes.txt", b"Hello Python", "text/plain")
        }
    )

    assert response.status_code == 201

    attachment_id = response.json()["id"]

    response = client.get(url, headers=shiva)

    assert response.status_code == 200
    assert len(response.json()) == 1

    download_url = f"{url}/{attachment_id}"

    response = client.get(
        download_url,
        headers=shiva
    )

    assert response.status_code == 200
    assert response.content == b"Hello Python"

    assert client.get(
        download_url,
        headers=reza
    ).status_code == 404

    assert client.get(
        url,
        headers=reza
    ).status_code == 404

    assert client.post(
        url,
        headers=reza,
        files={"file": ("notes.txt", b"Test")}
    ).status_code == 404

    assert client.post(
        url,
        headers=shiva,
        files={"file": ("program.exe", b"Test")}
    ).status_code == 415