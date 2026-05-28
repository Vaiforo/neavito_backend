from collections.abc import Callable

from fastapi.testclient import TestClient


def test_me_profile_password_and_avatar_flow(
    client: TestClient,
    register_user: Callable[..., dict],
    login_user: Callable[..., dict],
    auth_headers: Callable[[str], dict[str, str]],
) -> None:
    auth_payload = register_user(email='profile@example.com')
    headers = auth_headers(auth_payload['access_token'])

    me_response = client.get('/api/v1/me', headers=headers)
    assert me_response.status_code == 200
    assert me_response.json()['profile']['is_profile_complete'] is False

    update_profile_response = client.patch(
        '/api/v1/me/profile',
        json={
            'username': 'Андрей',
            'city': 'Москва',
            'address': 'ЦАО',
            'about': 'Продаю технику',
            'email': 'profile.updated@example.com',
        },
        headers=headers,
    )
    assert update_profile_response.status_code == 200
    updated_payload = update_profile_response.json()
    assert updated_payload['email'] == 'profile.updated@example.com'
    assert updated_payload['profile']['username'] == 'Андрей'
    assert updated_payload['profile']['is_profile_complete'] is True

    wrong_password_response = client.patch(
        '/api/v1/me/password',
        json={
            'current_password': 'wrongpass1',
            'password': 'newpassword123',
            'password_confirm': 'newpassword123',
        },
        headers=headers,
    )
    assert wrong_password_response.status_code == 400

    change_password_response = client.patch(
        '/api/v1/me/password',
        json={
            'current_password': 'password123',
            'password': 'newpassword123',
            'password_confirm': 'newpassword123',
        },
        headers=headers,
    )
    assert change_password_response.status_code == 200

    login_payload = login_user(email='profile.updated@example.com', password='newpassword123')
    avatar_headers = auth_headers(login_payload['access_token'])
    avatar_response = client.post(
        '/api/v1/me/avatar',
        headers=avatar_headers,
        files={'file': ('avatar.png', b'avatar-bytes', 'image/png')},
    )
    assert avatar_response.status_code == 200

    me_after_avatar = client.get('/api/v1/me', headers=avatar_headers)
    assert me_after_avatar.status_code == 200
    assert '/media/avatars/' in me_after_avatar.json()['profile']['avatar_url']


def test_profile_avatar_via_upload_id(
    client: TestClient,
    register_user: Callable[..., dict],
    auth_headers: Callable[[str], dict[str, str]],
) -> None:
    auth_payload = register_user(email='avatar-upload@example.com')
    headers = auth_headers(auth_payload['access_token'])

    upload_response = client.post(
        '/api/v1/uploads?purpose=avatar',
        files=[('files', ('avatar.webp', b'avatar-upload', 'image/webp'))],
        headers=headers,
    )
    assert upload_response.status_code == 201
    upload_payload = upload_response.json()
    assert len(upload_payload) == 1

    update_response = client.patch(
        '/api/v1/me/profile',
        json={'avatar_upload_id': upload_payload[0]['id']},
        headers=headers,
    )
    assert update_response.status_code == 200
    assert '/media/avatars/' in update_response.json()['profile']['avatar_url']
