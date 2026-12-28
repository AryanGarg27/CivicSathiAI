"""Exercise real PostgreSQL transaction races using isolated test schemas."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier, Event
import uuid

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app import auth, database, main, staff
from app.schemas import UpdateRequest


@pytest.fixture
def postgres(database_backend):
    if database_backend != 'postgres':
        pytest.skip('This test exercises PostgreSQL concurrency.')
    database.initialize()


@pytest.mark.parametrize('kind', ['case', 'service'])
def test_only_one_writer_can_transition_from_the_same_status(postgres, monkeypatch, kind):
    user_id = str(uuid.uuid4())
    with database.connect() as connection:
        connection.execute(
            'INSERT INTO users(id,email,full_name,password_hash,role,created_at) VALUES (?,?,?,?,?,?)',
            (user_id, 'race@example.test', 'Race Test', auth.password_hash('original-password-82'),
             'citizen', '2026-01-01'),
        )
        if kind == 'case':
            connection.execute(
                'INSERT INTO cases(id,category,summary,location,status,created_at,user_id) VALUES (?,?,?,?,?,?,?)',
                ('DEMO-RACE', 'grievance', 'Synthetic case', 'Sector 22', 'received', '2026-01-01', user_id),
            )
        else:
            connection.execute(
                'INSERT INTO service_requests(id,user_id,service_type,applicant_name,contact_phone,details,status,created_at) VALUES (?,?,?,?,?,?,?,?)',
                ('SRV-RACE', user_id, 'senior_card', 'Synthetic Test', '9876543210', '{}', 'received', '2026-01-01'),
            )
    staff.change_staff_access(user_id, 'grant', actor='test', reason='Synthetic identity verified',
                             expected_email='race@example.test', new_password='approved-password-93',
                             identity_verified=True)
    token, _ = auth.authenticate('race@example.test', 'approved-password-93')
    barrier = Barrier(2)
    real_connect = database.connect
    table = 'cases' if kind == 'case' else 'service_requests'

    class WaitForBothReaders:
        def __init__(self, row):
            self.row = row

        def fetchone(self):
            barrier.wait(timeout=10)
            return self.row

    class SynchronizedConnection:
        def __init__(self, connection):
            self.connection = connection

        def execute(self, query, args=()):
            cursor = self.connection.execute(query, args)
            if query == f'SELECT status FROM {table} WHERE id=?':
                return WaitForBothReaders(cursor.fetchone())
            return cursor

    @contextmanager
    def synchronized_connect():
        with real_connect() as connection:
            yield SynchronizedConnection(connection)

    monkeypatch.setattr(main, 'connect', synchronized_connect)

    def update(status):
        request = Request({'type': 'http', 'headers': [
            (b'cookie', ('civic_session=' + token).encode('ascii')),
        ]})
        try:
            handler = main.update if kind == 'case' else main.update_service_request
            handler('DEMO-RACE' if kind == 'case' else 'SRV-RACE',
                    UpdateRequest(status=status, note='Synthetic transition'), request)
            return 200
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(update, ['under_review', 'rejected']))
    assert sorted(results) == [200, 409]
    record = database.get_case('DEMO-RACE') if kind == 'case' else database.get_service_request('SRV-RACE')
    assert len(record['history']) == 1  # Seed record had no history; exactly one write succeeded.
    assert record['history'][0]['status'] == record['status']


def test_login_cannot_survive_concurrent_staff_approval_with_old_password(postgres, monkeypatch):
    user_id = str(uuid.uuid4())
    with database.connect() as connection:
        connection.execute(
            'INSERT INTO users(id,email,full_name,password_hash,role,created_at) VALUES (?,?,?,?,?,?)',
            (user_id, 'race@example.test', 'Race Test', auth.password_hash('original-password-82'),
             'citizen', '2026-01-01'),
        )
    password_checked, release_login, approval_started = Event(), Event(), Event()
    verify = auth.verify_password

    def paused_verify(password, encoded):
        result = verify(password, encoded)
        password_checked.set()
        assert release_login.wait(timeout=10)
        return result

    monkeypatch.setattr(auth, 'verify_password', paused_verify)
    real_connect = database.connect

    class ObserveApproval:
        def __init__(self, connection):
            self.connection = connection

        def execute(self, query, args=()):
            if query.startswith('SELECT id,email,password_hash FROM users'):
                approval_started.set()
            return self.connection.execute(query, args)

    @contextmanager
    def observed_connect():
        with real_connect() as connection:
            yield ObserveApproval(connection)

    monkeypatch.setattr(database, 'connect', observed_connect)
    with ThreadPoolExecutor(max_workers=2) as pool:
        login = pool.submit(auth.authenticate, 'race@example.test', 'original-password-82')
        assert password_checked.wait(timeout=10)
        approval = pool.submit(
            staff.change_staff_access, user_id, 'grant', actor='test', reason='Synthetic identity verified',
            expected_email='race@example.test', new_password='approved-password-93', identity_verified=True,
        )
        try:
            assert approval_started.wait(timeout=10)
        finally:
            release_login.set()
        token, user = login.result(timeout=10)
        approval.result(timeout=10)
    assert user['role'] == 'citizen'
    assert auth.current_user(token) is None
    assert auth.authenticate('race@example.test', 'original-password-82') is None
