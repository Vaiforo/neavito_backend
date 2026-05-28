from __future__ import annotations

from collections.abc import Callable, Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    from app.core.config import settings
    import app.api.v1.endpoints.chats as chats_endpoint
    import app.core.database as core_database
    import app.utils.seed as seed_module
    from app.main import create_app

    media_root = tmp_path / 'media'
    monkeypatch.setattr(settings, 'media_root', media_root)
    for path in (settings.media_root, settings.avatars_dir, settings.listings_dir, settings.temp_dir):
        path.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={'check_same_thread': False},
    )
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    monkeypatch.setattr(core_database, 'engine', engine, raising=True)
    monkeypatch.setattr(core_database, 'SessionLocal', testing_session_local, raising=True)
    monkeypatch.setattr(seed_module, 'SessionLocal', testing_session_local, raising=True)
    monkeypatch.setattr(chats_endpoint, 'SessionLocal', testing_session_local, raising=True)

    app = create_app()

    with TestClient(app) as test_client:
        yield test_client

    engine.dispose()


@pytest.fixture()
def auth_headers() -> Callable[[str], dict[str, str]]:
    def _auth_headers(token: str) -> dict[str, str]:
        return {'Authorization': f'Bearer {token}'}

    return _auth_headers


@pytest.fixture()
def register_user(client: TestClient) -> Callable[..., dict]:
    def _register_user(*, email: str, password: str = 'password123') -> dict:
        response = client.post(
            '/api/v1/auth/register',
            json={
                'email': email,
                'password': password,
                'password_confirm': password,
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _register_user


@pytest.fixture()
def login_user(client: TestClient) -> Callable[..., dict]:
    def _login_user(*, email: str, password: str = 'password123') -> dict:
        response = client.post(
            '/api/v1/auth/login',
            json={
                'email': email,
                'password': password,
            },
        )
        assert response.status_code == 200, response.text
        return response.json()

    return _login_user


@pytest.fixture()
def first_category_id(client: TestClient) -> int:
    response = client.get('/api/v1/categories')
    assert response.status_code == 200, response.text
    categories = response.json()
    assert categories, 'Expected seeded categories'
    return categories[0]['id']


@pytest.fixture()
def upload_listing_files(client: TestClient, auth_headers: Callable[[str], dict[str, str]]) -> Callable[..., list[dict]]:
    def _upload_listing_files(token: str, count: int = 1) -> list[dict]:
        files = []
        for index in range(count):
            files.append(
                (
                    'files',
                    (f'image-{index}.png', f'png-{index}'.encode(), 'image/png'),
                )
            )
        response = client.post('/api/v1/uploads?purpose=listing', files=files, headers=auth_headers(token))
        assert response.status_code == 201, response.text
        return response.json()

    return _upload_listing_files


@pytest.fixture()
def create_listing(
    client: TestClient,
    auth_headers: Callable[[str], dict[str, str]],
    first_category_id: int,
) -> Callable[..., dict]:
    def _create_listing(
        *,
        token: str,
        title: str = 'iPhone 12',
        description: str = 'Отличное состояние',
        price: float = 42000,
        city: str = 'Москва',
        address: str = 'ул. Тверская, 10',
        category_id: int | None = None,
        status: str = 'active',
        upload_ids: list[str] | None = None,
    ) -> dict:
        response = client.post(
            '/api/v1/listings',
            json={
                'title': title,
                'description': description,
                'price': price,
                'city': city,
                'address': address,
                'category_id': category_id or first_category_id,
                'status': status,
                'upload_ids': upload_ids,
            },
            headers=auth_headers(token),
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _create_listing
