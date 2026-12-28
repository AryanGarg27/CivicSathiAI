"""Staff authorization regressions run on SQLite and optional isolated PostgreSQL."""
import uuid
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app import auth, database, staff
from app.main import app

EMAIL = 'operator@example.test'
OLD_PASSWORD = 'registration-password-82'
NEW_PASSWORD = 'approved-staff-password-93'


@pytest.fixture
def account(database_backend, monkeypatch):
    monkeypatch.setenv('STAFF_EMAILS', EMAIL.upper())
    with TestClient(app) as client:
        result = client.post('/api/auth/register', json={
            'email': EMAIL, 'full_name': 'Test Operator', 'password': OLD_PASSWORD,
        })
        assert result.status_code == 201, result.text
        yield client, result.json()['user']['id']


def approve(user_id, **overrides):
    kwargs = dict(actor='test-operator', reason='Verified synthetic identity',
                  expected_email=EMAIL, new_password=NEW_PASSWORD, identity_verified=True)
    kwargs.update(overrides)
    staff.change_staff_access(user_id, 'grant', **kwargs)


def login(client, password=NEW_PASSWORD):
    return client.post('/api/auth/login', json={'email': EMAIL, 'password': password})


def test_claimed_staff_email_and_role_injection_cannot_grant_staff(account):
    client, user_id = account
    assert client.get('/api/auth/me').json()['user']['role'] == 'citizen'
    assert client.get('/api/admin/cases').status_code == 403
    assert client.get('/api/admin/service-requests').status_code == 403
    assert client.patch('/api/admin/cases/DEMO-NOT-FOUND',
                        json={'status': 'under_review'}).status_code == 403
    assert client.patch('/api/admin/service-requests/SRV-NOT-FOUND',
                        json={'status': 'under_review'}).status_code == 403
    injected = client.post('/api/auth/register', json={
        'email': 'injected@example.test', 'full_name': 'Injected Role',
        'password': OLD_PASSWORD, 'role': 'staff',
    })
    assert injected.status_code == 422
    assert client.patch('/api/profile', json={'role': 'staff'}).status_code == 422


def test_legacy_staff_flag_and_existing_session_fail_closed(account):
    client, user_id = account
    with database.connect() as connection:
        connection.execute("UPDATE users SET role='staff' WHERE id=?", (user_id,))
        # Recreate the pre-upgrade schema while preserving its user and session.
        connection.execute('DROP TABLE staff_role_events')
        connection.execute('DROP TABLE staff_authorizations')
    database.initialize()
    database.initialize()
    assert client.get('/api/auth/me').json()['user']['role'] == 'citizen'
    assert client.get('/api/admin/cases').status_code == 403
    result = login(client, OLD_PASSWORD)
    assert result.status_code == 200 and result.json()['user']['role'] == 'citizen'
    assert client.get('/api/admin/service-requests').status_code == 403


def test_approval_resets_credentials_revokes_sessions_and_persists_audit(account):
    client, user_id = account
    old_token = client.cookies.get('civic_session')
    approve(user_id)
    assert auth.current_user(old_token) is None
    assert client.get('/api/admin/cases').status_code == 401
    assert login(client, OLD_PASSWORD).status_code == 401
    result = login(client)
    assert result.status_code == 200 and result.json()['user']['role'] == 'staff'
    assert client.get('/api/admin/cases').status_code == 200
    assert client.get('/api/admin/service-requests').status_code == 200
    database.initialize()
    assert client.get('/api/auth/me').json()['user']['role'] == 'staff'
    with database.connect() as connection:
        events = connection.execute('SELECT action,actor,reason FROM staff_role_events WHERE user_id=?',
                                    (user_id,)).fetchall()
    assert [dict(event) for event in events] == [{
        'action': 'grant', 'actor': 'test-operator', 'reason': 'Verified synthetic identity',
    }]


def test_revocation_invalidates_all_sessions_and_new_login_is_citizen(account):
    client, user_id = account
    approve(user_id)
    assert login(client).status_code == 200
    token = client.cookies.get('civic_session')
    another_token, _ = auth.create_session(user_id)
    staff.change_staff_access(user_id, 'revoke', actor='test-operator', reason='Access ended')
    assert auth.current_user(token) is None and auth.current_user(another_token) is None
    assert client.get('/api/admin/cases').status_code == 401
    assert login(client).json()['user']['role'] == 'citizen'
    assert client.get('/api/admin/cases').status_code == 403
    with database.connect() as connection:
        assert connection.execute('SELECT user_id FROM staff_authorizations WHERE user_id=?',
                                  (user_id,)).fetchone() is None
        assert connection.execute("SELECT id FROM staff_role_events WHERE user_id=? AND action='revoke'",
                                  (user_id,)).fetchone() is not None


@pytest.mark.parametrize('overrides', [
    {'identity_verified': False}, {'expected_email': 'wrong@example.test'},
    {'new_password': OLD_PASSWORD}, {'new_password': 'weak'}, {'actor': ''}, {'reason': ''},
])
def test_invalid_approval_leaves_account_and_session_unchanged(account, overrides):
    client, user_id = account
    token = client.cookies.get('civic_session')
    with pytest.raises(ValueError):
        approve(user_id, **overrides)
    assert auth.current_user(token)['role'] == 'citizen'
    with database.connect() as connection:
        assert connection.execute('SELECT id FROM staff_role_events').fetchone() is None
    assert login(client, OLD_PASSWORD).status_code == 200


def test_nonexistent_account_cannot_be_approved(account):
    with pytest.raises(ValueError, match='Account not found'):
        approve(str(uuid.uuid4()))


def test_audit_failure_rolls_back_approval_password_and_session_changes(account, monkeypatch):
    client, user_id = account
    token = client.cookies.get('civic_session')
    real_connect = database.connect

    class FailAudit:
        def __init__(self, connection):
            self.connection = connection

        def execute(self, query, args=()):
            if query.startswith('INSERT INTO staff_role_events'):
                raise RuntimeError('Simulated audit failure')
            return self.connection.execute(query, args)

    @contextmanager
    def failing_connect():
        with real_connect() as connection:
            yield FailAudit(connection)

    with monkeypatch.context() as scoped:
        scoped.setattr(database, 'connect', failing_connect)
        with pytest.raises(RuntimeError, match='Simulated audit failure'):
            approve(user_id)
    assert auth.current_user(token)['role'] == 'citizen'
    assert login(client, OLD_PASSWORD).status_code == 200
    with database.connect() as connection:
        assert connection.execute('SELECT user_id FROM staff_authorizations').fetchone() is None


def test_cli_uses_hidden_password_prompt(account, monkeypatch, capsys):
    client, user_id = account
    monkeypatch.setattr(staff, 'getpass', lambda prompt: NEW_PASSWORD)
    staff.main(['grant', user_id, '--operator', 'test-operator', '--reason', 'Verified synthetic identity',
                '--expected-email', EMAIL, '--identity-verified'])
    output = capsys.readouterr().out
    assert NEW_PASSWORD not in output
    assert login(client).json()['user']['role'] == 'staff'
    staff.main(['revoke', user_id, '--operator', 'test-operator', '--reason', 'Demo completed'])
    assert login(client).json()['user']['role'] == 'citizen'


@pytest.mark.parametrize('token', [None, '', 'x' * 101, 'é' * 43, 'a b', '!' * 43])
def test_malformed_sessions_are_anonymous(token):
    assert auth.current_user(token) is None
    auth.revoke_session(token)
