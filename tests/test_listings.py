from collections.abc import Callable

from fastapi.testclient import TestClient


def test_listing_crud_with_uploaded_files_and_filters(
    client: TestClient,
    register_user: Callable[..., dict],
    auth_headers: Callable[[str], dict[str, str]],
    upload_listing_files: Callable[..., list[dict]],
    create_listing: Callable[..., dict],
    first_category_id: int,
) -> None:
    seller_auth = register_user(email='seller@example.com')
    buyer_auth = register_user(email='buyer@example.com')

    uploads = upload_listing_files(seller_auth['access_token'], count=2)
    listing = create_listing(
        token=seller_auth['access_token'],
        title='MacBook Air M2',
        description='Новый, коробка и чек',
        price=99000,
        city='Москва',
        address='м. Белорусская',
        category_id=first_category_id,
        upload_ids=[item['id'] for item in uploads],
    )
    listing_id = listing['id']

    assert listing['title'] == 'MacBook Air M2'
    assert listing['is_owner'] is True
    assert len(listing['photos']) == 2
    assert listing['status'] == 'active'

    public_list_response = client.get('/api/v1/listings')
    assert public_list_response.status_code == 200
    assert public_list_response.json()['meta']['total'] == 1

    filtered_response = client.get(
        f'/api/v1/listings?search=MacBook&category_id={first_category_id}&sort=price_desc'
    )
    assert filtered_response.status_code == 200
    assert filtered_response.json()['items'][0]['id'] == listing_id

    detail_response = client.get(
        f'/api/v1/listings/{listing_id}',
        headers=auth_headers(buyer_auth['access_token']),
    )
    assert detail_response.status_code == 200
    detail_payload = detail_response.json()
    assert detail_payload['is_owner'] is False
    assert detail_payload['can_write_message'] is True
    assert detail_payload['seller']['id'] == listing['seller']['id']

    update_response = client.patch(
        f'/api/v1/listings/{listing_id}',
        json={
            'title': 'MacBook Air M2 16/512',
            'price': 105000,
            'city': 'Санкт-Петербург',
        },
        headers=auth_headers(seller_auth['access_token']),
    )
    assert update_response.status_code == 200
    update_payload = update_response.json()
    assert update_payload['title'] == 'MacBook Air M2 16/512'
    assert update_payload['price'] == 105000
    assert update_payload['city'] == 'Санкт-Петербург'

    status_response = client.patch(
        f'/api/v1/listings/{listing_id}/status',
        json={'status': 'sold'},
        headers=auth_headers(seller_auth['access_token']),
    )
    assert status_response.status_code == 200
    assert status_response.json()['status'] == 'sold'

    delete_response = client.delete(
        f'/api/v1/listings/{listing_id}',
        headers=auth_headers(seller_auth['access_token']),
    )
    assert delete_response.status_code == 200

    not_found_response = client.get(f'/api/v1/listings/{listing_id}')
    assert not_found_response.status_code == 404


def test_draft_visibility_and_direct_photo_management(
    client: TestClient,
    register_user: Callable[..., dict],
    auth_headers: Callable[[str], dict[str, str]],
    create_listing: Callable[..., dict],
) -> None:
    seller_auth = register_user(email='draft-owner@example.com')
    stranger_auth = register_user(email='draft-stranger@example.com')

    draft_listing = create_listing(
        token=seller_auth['access_token'],
        title='Черновик объявления',
        status='draft',
    )
    listing_id = draft_listing['id']

    owner_detail = client.get(
        f'/api/v1/listings/{listing_id}',
        headers=auth_headers(seller_auth['access_token']),
    )
    assert owner_detail.status_code == 200
    assert owner_detail.json()['status'] == 'draft'

    stranger_detail = client.get(
        f'/api/v1/listings/{listing_id}',
        headers=auth_headers(stranger_auth['access_token']),
    )
    assert stranger_detail.status_code == 404

    public_feed = client.get('/api/v1/listings')
    assert public_feed.status_code == 200
    assert public_feed.json()['meta']['total'] == 0

    direct_upload_response = client.post(
        f'/api/v1/listings/{listing_id}/photos',
        files=[('files', ('direct.png', b'direct', 'image/png'))],
        headers=auth_headers(seller_auth['access_token']),
    )
    assert direct_upload_response.status_code == 201
    photos = direct_upload_response.json()
    assert len(photos) == 1

    delete_photo_response = client.delete(
        f"/api/v1/listings/{listing_id}/photos/{photos[0]['id']}",
        headers=auth_headers(seller_auth['access_token']),
    )
    assert delete_photo_response.status_code == 200

    my_listings_response = client.get(
        '/api/v1/me/listings?status=draft',
        headers=auth_headers(seller_auth['access_token']),
    )
    assert my_listings_response.status_code == 200
    assert my_listings_response.json()['meta']['total'] == 1
