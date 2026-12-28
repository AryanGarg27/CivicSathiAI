"""Password hashing and opaque, database-backed login sessions."""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from app import database
from app.database import connect

SESSION_DAYS = 14
# Legacy users.role flags alone are not proof of authorized staff provisioning.
EFFECTIVE_ROLE_SQL = """CASE WHEN users.role='staff' AND EXISTS (
    SELECT 1 FROM staff_authorizations WHERE user_id=users.id
) THEN 'staff' ELSE 'citizen' END"""
SESSION_PATTERN = re.compile(r'[A-Za-z0-9_-]{43}', re.ASCII)


def valid_session_token(token):
    return isinstance(token, str) and SESSION_PATTERN.fullmatch(token) is not None



def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    derived = hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return 'scrypt$' + salt.hex() + '$' + derived.hex()


def verify_password(password, encoded):
    try:
        algorithm, salt, expected = encoded.split('$')
        if algorithm != 'scrypt':
            return False
        actual = password_hash(password, bytes.fromhex(salt)).split('$')[2]
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def session_digest(token):
    return hashlib.sha256(token.encode('ascii')).hexdigest()


def _create_session(connection, user_id):
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=SESSION_DAYS)
    connection.execute('DELETE FROM sessions WHERE expires_at < ?', (now.isoformat(),))
    connection.execute('INSERT INTO sessions(token_hash,user_id,created_at,expires_at) VALUES (?,?,?,?)',
                       (session_digest(token), user_id, now.isoformat(), expires.isoformat()))
    return token, expires


def create_session(user_id, connection=None):
    if connection is not None:
        return _create_session(connection, user_id)
    with connect() as connection:
        return _create_session(connection, user_id)


def authenticate(email, password):
    # Lock the account until the session is written. Concurrent provisioning must
    # not turn a login using the pre-approval password into a new staff session.
    with connect() as connection:
        connection.execute('BEGIN IMMEDIATE')
        lock = ' FOR UPDATE OF users' if database.POSTGRES_URL else ''
        row = connection.execute(
            f'SELECT users.id,users.email,users.full_name,users.password_hash,{EFFECTIVE_ROLE_SQL} AS role '
            'FROM users WHERE email=?' + lock, (email,)
        ).fetchone()
        if row is None or not verify_password(password, row['password_hash']):
            return None
        token, _ = _create_session(connection, row['id'])
        user = {key: row[key] for key in ('id', 'email', 'full_name', 'role')}
        return token, user


def current_user(token):
    if not valid_session_token(token):
        return None
    with connect() as c:
        row = c.execute(f'SELECT users.id,users.email,users.full_name,users.phone,users.address,{EFFECTIVE_ROLE_SQL} AS role FROM sessions JOIN users ON users.id=sessions.user_id WHERE sessions.token_hash=? AND sessions.expires_at>?',
                        (session_digest(token), datetime.now(timezone.utc).isoformat())).fetchone()
        return dict(row) if row else None


def revoke_session(token):
    if valid_session_token(token):
        with connect() as c:
            c.execute('DELETE FROM sessions WHERE token_hash=?', (session_digest(token),))

