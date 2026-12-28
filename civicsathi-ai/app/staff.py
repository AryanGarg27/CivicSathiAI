"""Operator-only staff provisioning: python -m app.staff --help.

No HTTP endpoint imports or exposes these commands. The operator must verify the
person and account out of band; a claimed email alone is never sufficient.
"""
import argparse
from datetime import datetime, timezone
from getpass import getpass
from uuid import UUID, uuid4

from app import database
from app.auth import password_hash, verify_password


def change_staff_access(user_id, action, *, actor, reason, expected_email=None,
                        new_password=None, identity_verified=False):
    """Persist authorization, credential reset, session revocation and audit atomically."""
    user_id = str(UUID(user_id))
    actor, reason = actor.strip(), reason.strip()
    if action not in {'grant', 'revoke'}:
        raise ValueError('Action must be grant or revoke.')
    if not 1 <= len(actor) <= 100 or not 1 <= len(reason) <= 500:
        raise ValueError('Provide an operator identifier (1-100 chars) and reason (1-500 chars).')
    if action == 'grant':
        if not identity_verified or not expected_email or not expected_email.strip():
            raise ValueError('Confirm identity out of band and provide the expected account email.')
        if (not isinstance(new_password, str) or not 12 <= len(new_password) <= 128
                or new_password != new_password.strip()
                or not any(ch.isalpha() for ch in new_password)
                or not any(ch.isdigit() for ch in new_password)):
            raise ValueError('Use a new 12-128 character password with a letter and a number, without outer whitespace.')
        encoded = password_hash(new_password)
    now = datetime.now(timezone.utc).isoformat()
    with database.connect() as connection:
        connection.execute('BEGIN IMMEDIATE')
        # Serialize grants/revocations for this account on PostgreSQL.
        lock = ' FOR UPDATE' if database.POSTGRES_URL else ''
        user = connection.execute(
            'SELECT id,email,password_hash FROM users WHERE id=?' + lock, (user_id,)
        ).fetchone()
        if user is None:
            raise ValueError('Account not found. Register a citizen account first.')
        if action == 'grant':
            if user['email'].casefold() != expected_email.strip().casefold():
                raise ValueError('Account ID and expected email do not match.')
            if verify_password(new_password, user['password_hash']):
                raise ValueError('Staff approval requires a different password.')
            connection.execute(
                """INSERT INTO staff_authorizations(user_id,granted_by,granted_at,reason)
                   VALUES (?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
                   granted_by=excluded.granted_by, granted_at=excluded.granted_at,
                   reason=excluded.reason""",
                (user_id, actor, now, reason),
            )
            connection.execute("UPDATE users SET role='staff',password_hash=? WHERE id=?",
                               (encoded, user_id))
        else:
            connection.execute('DELETE FROM staff_authorizations WHERE user_id=?', (user_id,))
            connection.execute("UPDATE users SET role='citizen' WHERE id=?", (user_id,))
        connection.execute('DELETE FROM sessions WHERE user_id=?', (user_id,))
        connection.execute(
            'INSERT INTO staff_role_events(id,user_id,action,actor,reason,created_at) VALUES (?,?,?,?,?,?)',
            (str(uuid4()), user_id, action, actor, reason, now),
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['grant', 'revoke'])
    parser.add_argument('user_id', type=UUID)
    parser.add_argument('--operator', required=True, help='Operator identifier for the durable audit record.')
    parser.add_argument('--reason', required=True, help='Approval/revocation reason; never include secrets.')
    parser.add_argument('--expected-email', help='Required for grant; checked against the exact user ID.')
    parser.add_argument('--identity-verified', action='store_true',
                        help='Attest that this person and account were verified out of band.')
    args = parser.parse_args(argv)
    password = None
    if args.action == 'grant':
        if not args.identity_verified or not args.expected_email:
            parser.error('Grant requires --expected-email and --identity-verified.')
        password = getpass('New staff password (hidden): ')
        if password != getpass('Confirm new staff password (hidden): '):
            parser.error('Passwords do not match.')
    database.initialize()
    try:
        change_staff_access(str(args.user_id), args.action, actor=args.operator,
                            reason=args.reason, expected_email=args.expected_email,
                            new_password=password, identity_verified=args.identity_verified)
    except ValueError as exc:
        parser.error(str(exc))
    print('Staff access updated; previous sessions revoked. Sign in again.')


if __name__ == '__main__':
    main()
