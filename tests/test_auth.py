from fastapi.testclient import TestClient


def test_auth_register_login_refresh_logout_flow(client: TestClient) -> None:
    register_response = client.post(
        '/api/v1/auth/register',
        json={
            'email': 'user@example.com',
            'password': 'password123',
            'password_confirm': 'password123',
        },
    )
    assert register_response.status_code == 201
    register_payload = register_response.json()
    assert register_payload['token_type'] == 'bearer'
    assert register_payload['user']['email'] == 'user@example.com'
    assert register_payload['user']['is_profile_complete'] is False

    duplicate_response = client.post(
        '/api/v1/auth/register',
        json={
            'email': 'user@example.com',
            'password': 'password123',
            'password_confirm': 'password123',
        },
    )
    assert duplicate_response.status_code == 409

    login_response = client.post(
        '/api/v1/auth/login',
        json={'email': 'USER@example.com', 'password': 'password123'},
    )
    assert login_response.status_code == 200
    login_payload = login_response.json()
    assert login_payload['access_token']
    assert login_payload['refresh_token']

    invalid_login_response = client.post(
        '/api/v1/auth/login',
        json={'email': 'user@example.com', 'password': 'wrongpass1'},
    )
    assert invalid_login_response.status_code == 401

    refresh_response = client.post(
        '/api/v1/auth/refresh',
        json={'refresh_token': login_payload['refresh_token']},
    )
    assert refresh_response.status_code == 200
    refresh_payload = refresh_response.json()
    assert refresh_payload['refresh_token'] != login_payload['refresh_token']

    revoked_refresh_response = client.post(
        '/api/v1/auth/refresh',
        json={'refresh_token': login_payload['refresh_token']},
    )
    assert revoked_refresh_response.status_code == 401
    assert 'revoked' in revoked_refresh_response.json()['detail'].lower()

    logout_response = client.post(
        '/api/v1/auth/logout',
        json={'refresh_token': refresh_payload['refresh_token']},
    )
    assert logout_response.status_code == 200
    assert logout_response.json()['message'] == 'Logged out successfully'

    logged_out_refresh_response = client.post(
        '/api/v1/auth/refresh',
        json={'refresh_token': refresh_payload['refresh_token']},
    )
    assert logged_out_refresh_response.status_code == 401
