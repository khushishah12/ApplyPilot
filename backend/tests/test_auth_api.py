"""API integration tests for authentication, authorization, and account routes."""

from fastapi.testclient import TestClient


def test_register_login_me_and_logout_flow(client: TestClient) -> None:
    register_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Alex@Example.com",
            "password": "Password123",
            "full_name": "Alex Rivera",
        },
    )
    assert register_resp.status_code == 201
    reg_data = register_resp.json()
    assert reg_data["access_token"]
    assert reg_data["token_type"] == "bearer"
    assert reg_data["user"]["email"] == "alex@example.com"
    assert reg_data["user"]["full_name"] == "Alex Rivera"
    assert "hashed_password" not in reg_data["user"]

    # Protected /me works via cookie or Bearer header
    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {reg_data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "alex@example.com"

    # Duplicate email returns 409 Conflict
    dup_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alex@example.com",
            "password": "Password123",
            "full_name": "Duplicate User",
        },
    )
    assert dup_resp.status_code == 409

    # Logout clears cookie
    logout_resp = client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200

    # Unauthenticated /me fails with 401 after cookie cleared and no Bearer header
    unauth_resp = client.get("/api/v1/auth/me")
    assert unauth_resp.status_code == 401

    # Login succeeds with valid credentials
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "Password123"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["access_token"]

    # Invalid password fails with 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401


def test_update_user_and_change_password(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "jordan@example.com",
            "password": "Password123",
            "full_name": "Jordan Lee",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    patch_resp = client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"full_name": "Jordan M. Lee"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["full_name"] == "Jordan M. Lee"

    bad_pw = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "WrongPassword1", "new_password": "NewPassword456"},
    )
    assert bad_pw.status_code == 400

    ok_pw = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "Password123", "new_password": "NewPassword456"},
    )
    assert ok_pw.status_code == 200

    login_new = client.post(
        "/api/v1/auth/login",
        json={"email": "jordan@example.com", "password": "NewPassword456"},
    )
    assert login_new.status_code == 200


def test_register_rejects_weak_password(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@example.com",
            "password": "onlyletters",
            "full_name": "Weak Password",
        },
    )
    assert resp.status_code == 422
