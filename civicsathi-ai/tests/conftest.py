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


@pytest.fixture(params=['sqlite', 'postgres'])
def database_backend(request, isolate_database, monkeypatch):
    """Use only temporary SQLite or an isolated schema in an explicit test database."""
    import os
    import uuid
    from app import database
    monkeypatch.delenv('VERCEL', raising=False)
    if request.param == 'sqlite':
        yield 'sqlite'
        return
    url = os.getenv('CIVICSATHI_TEST_POSTGRES_URL')
    if not url:
        pytest.skip('Set CIVICSATHI_TEST_POSTGRES_URL to a disposable test database.')
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo
    schema = 'test_' + uuid.uuid4().hex
    with psycopg.connect(url, autocommit=True) as connection:
        connection.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    try:
        scoped_url = make_conninfo(url, options=f'-c search_path={schema}')
        monkeypatch.setattr(database, 'POSTGRES_URL', scoped_url)
        yield 'postgres'
    finally:
        with psycopg.connect(url, autocommit=True) as connection:
            connection.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))
