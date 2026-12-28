import pytest


@pytest.fixture(autouse=True)
def isolate_audit(tmp_path, monkeypatch):
    monkeypatch.setenv('AUDIT_LOG_PATH', str(tmp_path / 'audit.jsonl'))
    from app.main import AUTH_ATTEMPTS
    AUTH_ATTEMPTS.clear()


@pytest.fixture(autouse=True)
def isolate_database(tmp_path, monkeypatch):
    # Unit/API tests must never use a developer's configured hosted database.
    from app import database
    monkeypatch.setattr(database, 'POSTGRES_URL', None)
    monkeypatch.setattr(database, 'DB', tmp_path / 'test.db')
