from collections.abc import Callable

from fastapi.testclient import TestClient


def test_favorites_and_public_user_views(
    client: TestClient,
    register_user: Callable[..., dict],
    auth_headers: Callable[[str], dict[str, str]],
    create_listing: Callable[..., dict],
) -> None:
    seller_auth = register_user(email='fav-seller@example.com')
    buyer_auth = register_user(email='fav-buyer@example.com')

    active_listing = create_listing(
        token=seller_auth['access_token'],
        title='PlayStation 5',
        description='В идеале',
        price=45000,
    )
    sold_listing = create_listing(
        token=seller_auth['access_token'],
        title='Nintendo Switch',
        description='Продано недавно',
        price=18000,
        status='sold',
    )

    own_favorite_response = client.post(
        f"/api/v1/favorites/{active_listing['id']}",
        headers=auth_headers(seller_auth['access_token']),
    )
    assert own_favorite_response.status_code == 400

    add_favorite_response = client.post(
        f"/api/v1/favorites/{active_listing['id']}",
        headers=auth_headers(buyer_auth['access_token']),
    )
    assert add_favorite_response.status_code == 201

    favorites_response = client.get('/api/v1/favorites', headers=auth_headers(buyer_auth['access_token']))
    assert favorites_response.status_code == 200
    favorites_payload = favorites_response.json()
    assert favorites_payload['meta']['total'] == 1
    assert favorites_payload['items'][0]['is_favorite'] is True

    favorite_detail_response = client.get(
        f"/api/v1/listings/{active_listing['id']}",
        headers=auth_headers(buyer_auth['access_token']),
    )
    assert favorite_detail_response.status_code == 200
    assert favorite_detail_response.json()['is_favorite'] is True

    remove_favorite_response = client.delete(
        f"/api/v1/favorites/{active_listing['id']}",
        headers=auth_headers(buyer_auth['access_token']),
    )
    assert remove_favorite_response.status_code == 200

    remove_missing_favorite_response = client.delete(
        f"/api/v1/favorites/{active_listing['id']}",
        headers=auth_headers(buyer_auth['access_token']),
    )
    assert remove_missing_favorite_response.status_code == 404

    seller_profile_response = client.get(f"/api/v1/users/{active_listing['seller']['id']}")
    assert seller_profile_response.status_code == 200
    seller_profile = seller_profile_response.json()
    assert seller_profile['items_count_active'] == 1
    assert seller_profile['items_count_sold'] == 1

    public_active_response = client.get(f"/api/v1/users/{active_listing['seller']['id']}/listings")
    assert public_active_response.status_code == 200
    assert public_active_response.json()['meta']['total'] == 1
    assert public_active_response.json()['items'][0]['title'] == 'PlayStation 5'

    public_sold_response = client.get(f"/api/v1/users/{active_listing['seller']['id']}/listings?status=sold")
    assert public_sold_response.status_code == 200
    assert public_sold_response.json()['meta']['total'] == 1
    assert public_sold_response.json()['items'][0]['title'] == sold_listing['title']
