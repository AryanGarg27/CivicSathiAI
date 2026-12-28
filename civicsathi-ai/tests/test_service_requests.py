"""Regression coverage for durable service-request lookup and queue pagination."""
import json

import pytest
from fastapi.testclient import TestClient

from app import database
from app.main import app
from app.staff import change_staff_access


@pytest.fixture
def account(monkeypatch):
    monkeypatch.setenv('STAFF_EMAILS', '')
    with TestClient(app) as client:
        response = client.post('/api/auth/register', json={
            'email': 'owner@example.test',
            'full_name': 'Test Owner',
            'password': 'service-test-password-82',
        })
        assert response.status_code == 201, response.text
        yield client, response.json()['user']['id']


def insert_request(connection, request_id, user_id, created_at='2026-01-01T00:00:00+00:00'):
    connection.execute(
        'INSERT INTO service_requests(id,user_id,service_type,applicant_name,contact_phone,details,status,created_at) VALUES (?,?,?,?,?,?,?,?)',
        (request_id, user_id, 'senior_card', 'Test Owner', '9876543210',
         json.dumps({'beneficiary_name': 'Test Owner'}), 'received', created_at),
    )
    connection.execute(
        'INSERT INTO service_request_history(request_id,status,created_at,note) VALUES (?,?,?,?)',
        (request_id, 'received', created_at, 'Created for regression test.'),
    )


def test_old_request_remains_trackable_and_updatable(account):
    client, user_id = account
    with database.connect() as connection:
        insert_request(connection, 'SRV-OLDEST', user_id, '2025-01-01T00:00:00+00:00')
        for index in range(1000):
            insert_request(connection, f'SRV-NEW-{index:04}', user_id)

    response = client.get('/api/my/requests/SRV-OLDEST')
    assert response.status_code == 200, response.text
    assert response.json()['id'] == 'SRV-OLDEST'
    assert response.json()['history'][0]['note'] == 'Created for regression test.'
    record = database.get_service_request('SRV-OLDEST')
    assert record['details'] == {'beneficiary_name': 'Test Owner'}

    # Staff provisioning is explicit in this test, not based on a claimed email.
    approve_staff(client, user_id)
    updated = client.patch('/api/admin/service-requests/SRV-OLDEST',
                           json={'status': 'under_review', 'note': 'Review started.'})
    assert updated.status_code == 200, updated.text
    assert updated.json()['status'] == 'under_review'
    assert [event['status'] for event in updated.json()['history']] == ['received', 'under_review']


def test_tracking_preserves_ownership_and_missing_record_behavior(account):
    client, user_id = account
    with database.connect() as connection:
        insert_request(connection, 'SRV-PRIVATE', user_id)
    client.post('/api/auth/logout')
    assert client.get('/api/my/requests/SRV-PRIVATE').status_code == 401
    registered = client.post('/api/auth/register', json={
        'email': 'other@example.test', 'full_name': 'Other Citizen',
        'password': 'other-test-password-82',
    })
    assert registered.status_code == 201
    assert client.get('/api/my/requests/SRV-PRIVATE').status_code == 404
    assert client.get('/api/my/requests/SRV-MISSING').status_code == 404
    assert database.get_service_request('SRV-MISSING') is None
    assert client.get('/api/my/service-requests').json() == []
    assert client.get('/api/admin/service-requests').status_code == 403


def test_queue_pages_have_stable_order_and_preserve_response_shapes(account):
    client, user_id = account
    with database.connect() as connection:
        for index in range(5):
            insert_request(connection, f'SRV-{index}', user_id)
    first = client.get('/api/my/service-requests?limit=2&offset=0')
    second = client.get('/api/my/service-requests?limit=2&offset=2')
    assert first.status_code == second.status_code == 200
    assert [item['id'] for item in first.json()] == ['SRV-4', 'SRV-3']
    assert [item['id'] for item in second.json()] == ['SRV-2', 'SRV-1']
    assert client.get('/api/my/service-requests?offset=5').json() == []
    assert first.json()[0]['details']['beneficiary_name'] == 'Test Owner'
    assert len(first.json()[0]['history']) == 1
    approve_staff(client, user_id)
    staff = client.get('/api/admin/service-requests?limit=2&offset=2')
    assert staff.status_code == 200
    assert set(staff.json()) == {'requests', 'labels', 'transitions'}
    assert [item['id'] for item in staff.json()['requests']] == ['SRV-2', 'SRV-1']


@pytest.mark.parametrize('query', ['limit=0', 'limit=101', 'offset=-1', 'limit=invalid'])
@pytest.mark.parametrize('path', ['/api/my/service-requests', '/api/admin/service-requests'])
def test_queue_pagination_rejects_invalid_bounds(account, path, query):
    client, user_id = account
    approve_staff(client, user_id)
    assert client.get(f'{path}?{query}').status_code == 422


def approve_staff(client, user_id):
    change_staff_access(user_id, 'grant', actor='test-operator',
                        reason='Verified synthetic account', expected_email='owner@example.test',
                        new_password='approved-staff-password-93', identity_verified=True)
    response = client.post('/api/auth/login', json={
        'email': 'owner@example.test', 'password': 'approved-staff-password-93',
    })
    assert response.status_code == 200 and response.json()['user']['role'] == 'staff'
