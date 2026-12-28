# Staff access: operator and upgrade runbook

## Security model

Public registration always creates a citizen account. A matching email in the obsolete STAFF_EMAILS variable has no effect. Sending a role field to signup or profile endpoints is rejected.

Effective staff access requires both users.role='staff' and a staff_authorizations record. This check applies to existing sessions and fresh logins. Existing role flags are retained for data compatibility but no longer grant staff privileges by themselves.

Only a trusted operator with application/database access can run the provisioning command. There is no HTTP endpoint for it. The operator identifier is an audit label, not a second authentication system: access to the host and database is the administrative trust boundary.

## Before approving an account

1. Verify the staff member and their account control through a trusted, independent channel. An email string, screenshot or matching profile name is not sufficient.
2. Have the verified person register a citizen account and provide their exact account UUID (available from the authenticated /api/auth/me response). Match it to their expected email.
3. Resolve suspected impersonation or pre-registered email collisions before proceeding. Do not approve an account based only on its email.
4. Choose a new strong, unique password and deliver it privately to the verified person. Approval refuses the existing password. This reset prevents a person who registered the account earlier from retaining access with that old password.

The application does not automatically verify email ownership or provide password recovery. This is an operator-mediated workflow, not a claim that those features exist.

## Grant access

From civicsathi-ai/ in a trusted environment configured for the intended database:

~~~sh
python -m app.staff grant ACCOUNT_UUID --operator OPERATOR_ID --reason "Identity and account verified" --expected-email staff@example.test --identity-verified
~~~

Replace placeholders with verified values. The command prompts twice for the new password with hidden input. Never put passwords, database URLs or tokens in command arguments, GitHub, audit reasons, screenshots or chat.

Granting access atomically:
- Resets the account password.
- Creates or updates its explicit authorization record.
- Sets the compatibility role field to staff.
- Deletes every existing login session for the account.
- Inserts a durable staff_role_events audit record.

Any database failure rolls back the whole transaction, including the credential change and session deletion. After success, the user signs in again with the new password.

## Revoke access

~~~sh
python -m app.staff revoke ACCOUNT_UUID --operator OPERATOR_ID --reason "Access no longer required"
~~~

Revocation removes the authorization record, changes the compatibility role to citizen, invalidates sessions and records a durable event. A subsequent login has citizen permissions. This affects future authorization checks; it does not cancel a request already executing.

## Upgrade from email-based staff registration

- Back up the database and deploy the new code consistently across all instances.
- Stop old instances and disable old deployments sharing the same database. Old code can still trust legacy role flags and must not serve traffic.
- Startup adds staff_authorizations and staff_role_events idempotently on SQLite and PostgreSQL. Existing users, reports and histories remain intact.
- All legacy staff accounts without explicit authorization now have citizen access, including when using existing sessions.
- Review each legitimate staff member and grant access through this command. Existing staff passwords and sessions must not carry over.
- Remove STAFF_EMAILS from hosting variables and local configuration.
- Re-running initialization preserves explicit authorizations; it does not revoke reviewed staff.
- Do not downgrade to the old email-based authorization implementation. Fix deployment problems forward.

This change does not approve any account automatically. Deployment creates the authorization tables and makes legacy staff flags insufficient. If merging triggers automatic deployment, coordinate these upgrade steps before merging. Provisioning is a separate operator action against the explicitly configured database.

## Audit and limits

The database records user UUID, action, operator identifier, reason and timestamp. Passwords and raw sessions are not included. Keep reasons free of personal documents or secrets. Operators with direct database access can alter these tables; this audit is durable but not tamper-proof.

MFA, automated email verification, account recovery, managed staff identity, and a full versioned migration framework remain future work. Tests cover SQLite and disposable PostgreSQL schemas, not every hosting configuration.
