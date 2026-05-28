from fastapi.testclient import TestClient


def test_root_and_health(client: TestClient) -> None:
    root_response = client.get('/')
    assert root_response.status_code == 200
    root_payload = root_response.json()
    assert root_payload['name'] == 'Neavito API'
    assert root_payload['api_prefix'] == '/api/v1'

    health_response = client.get('/api/v1/health')
    assert health_response.status_code == 200
    assert health_response.json() == {'status': 'ok'}
