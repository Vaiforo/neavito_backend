from collections.abc import Callable

from fastapi.testclient import TestClient


def test_categories_and_upload_validation(
    client: TestClient,
    register_user: Callable[..., dict],
    auth_headers: Callable[[str], dict[str, str]],
) -> None:
    categories_response = client.get('/api/v1/categories')
    assert categories_response.status_code == 200
    categories = categories_response.json()
    assert len(categories) >= 10
    assert any(item['name'] == 'Электроника' for item in categories)

    auth_payload = register_user(email='uploads@example.com')
    headers = auth_headers(auth_payload['access_token'])

    upload_response = client.post(
        '/api/v1/uploads?purpose=listing',
        files=[
            ('files', ('one.png', b'one', 'image/png')),
            ('files', ('two.jpg', b'two', 'image/jpeg')),
        ],
        headers=headers,
    )
    assert upload_response.status_code == 201
    uploaded_items = upload_response.json()
    assert len(uploaded_items) == 2
    assert uploaded_items[0]['purpose'] == 'listing'
    assert '/media/temp/listing/' in uploaded_items[0]['url']

    invalid_upload_response = client.post(
        '/api/v1/uploads?purpose=listing',
        files=[('files', ('bad.txt', b'bad', 'text/plain'))],
        headers=headers,
    )
    assert invalid_upload_response.status_code == 400
    assert 'only jpg' in invalid_upload_response.json()['detail'].lower()
