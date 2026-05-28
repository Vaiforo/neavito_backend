from collections.abc import Callable

from fastapi.testclient import TestClient


def test_chat_flow_messages_read_and_websocket(
    client: TestClient,
    register_user: Callable[..., dict],
    auth_headers: Callable[[str], dict[str, str]],
    create_listing: Callable[..., dict],
) -> None:
    seller_auth = register_user(email='chat-seller@example.com')
    buyer_auth = register_user(email='chat-buyer@example.com')

    listing = create_listing(
        token=seller_auth['access_token'],
        title='GoPro Hero',
        description='Почти новая камера',
        price=21000,
    )

    own_chat_response = client.post(
        f"/api/v1/listings/{listing['id']}/chat",
        headers=auth_headers(seller_auth['access_token']),
    )
    assert own_chat_response.status_code == 400

    create_chat_response = client.post(
        f"/api/v1/listings/{listing['id']}/chat",
        headers=auth_headers(buyer_auth['access_token']),
    )
    assert create_chat_response.status_code == 200
    chat_payload = create_chat_response.json()
    assert chat_payload['created'] is True
    chat_id = chat_payload['chat_id']

    repeat_chat_response = client.post(
        f"/api/v1/listings/{listing['id']}/chat",
        headers=auth_headers(buyer_auth['access_token']),
    )
    assert repeat_chat_response.status_code == 200
    assert repeat_chat_response.json()['created'] is False
    assert repeat_chat_response.json()['chat_id'] == chat_id

    buyer_chats_response = client.get('/api/v1/chats', headers=auth_headers(buyer_auth['access_token']))
    assert buyer_chats_response.status_code == 200
    assert buyer_chats_response.json()['meta']['total'] == 1

    blank_message_response = client.post(
        f'/api/v1/chats/{chat_id}/messages',
        json={'text': '   '},
        headers=auth_headers(buyer_auth['access_token']),
    )
    assert blank_message_response.status_code == 400

    with client.websocket_connect(
        f"/api/v1/chats/ws/chats/{chat_id}?token={buyer_auth['access_token']}"
    ) as websocket:
        connected_payload = websocket.receive_json()
        assert connected_payload['type'] == 'connected'
        websocket.send_text('ping')
        pong_payload = websocket.receive_json()
        assert pong_payload == {'type': 'pong', 'chat_id': chat_id}

    message_response = client.post(
        f'/api/v1/chats/{chat_id}/messages',
        json={'text': 'Здравствуйте, товар актуален?'},
        headers=auth_headers(buyer_auth['access_token']),
    )
    assert message_response.status_code == 201
    message_payload = message_response.json()
    assert message_payload['text'] == 'Здравствуйте, товар актуален?'
    assert message_payload['is_read'] is False

    seller_chats_response = client.get('/api/v1/chats', headers=auth_headers(seller_auth['access_token']))
    assert seller_chats_response.status_code == 200
    seller_chat_item = seller_chats_response.json()['items'][0]
    assert seller_chat_item['unread_count'] == 1
    assert seller_chat_item['last_message']['text'] == 'Здравствуйте, товар актуален?'

    chat_detail_response = client.get(f'/api/v1/chats/{chat_id}', headers=auth_headers(seller_auth['access_token']))
    assert chat_detail_response.status_code == 200
    assert chat_detail_response.json()['unread_count'] == 1

    messages_response = client.get(
        f'/api/v1/chats/{chat_id}/messages',
        headers=auth_headers(seller_auth['access_token']),
    )
    assert messages_response.status_code == 200
    messages_payload = messages_response.json()
    assert messages_payload['meta']['total'] == 1
    assert messages_payload['items'][0]['id'] == message_payload['id']

    read_response = client.post(f'/api/v1/chats/{chat_id}/read', headers=auth_headers(seller_auth['access_token']))
    assert read_response.status_code == 200
    assert read_response.json()['updated_count'] == 1

    second_read_response = client.post(
        f'/api/v1/chats/{chat_id}/read',
        headers=auth_headers(seller_auth['access_token']),
    )
    assert second_read_response.status_code == 200
    assert second_read_response.json()['updated_count'] == 0
