# CivicSathi AI: professional development scope

## Product goal

Help a Chandigarh resident prepare, review and track a civic report, and help an authorized operator triage it with an auditable history.

This is an independent demonstration system. A CivicSathi tracking number is not an official government acknowledgement. Government submission, hospital booking and eligibility decisions remain outside the product until a documented, authorized integration exists.

## Existing foundation verified in source

- FastAPI serves a same-origin HTML/CSS/JavaScript application.
- Individual accounts use database-backed sessions; API routes enforce account ownership and staff access.
- Complaint reports support confirmation, request IDs, photo evidence and status history.
- Service requests support citizen tracking and a staff status queue.
- Text/photo adapters validate structured outputs and offer fallback behavior.
- SQLite supports local runs; a psycopg adapter supports PostgreSQL hosting.
- Tests cover reporting, uploads, provider failures, transitions and legacy SQLite migration.

Keep this modular monolith and existing UI for the first release. A React rewrite or microservices split is not a prerequisite for reliability.

## First improvement: service-request reliability

The original get_service_request implementation searched only the newest 1,000 requests and hydrated every matching list entry's history. An older record could therefore return no result even though it still existed.

This change:
- Retrieves one request by its indexed primary key and loads only that request's history.
- Preserves details decoding and chronological history.
- Adds optional limit (1–100) and offset (nonnegative) parameters to citizen and staff service-request lists.
- Orders queue results by created_at DESC, id DESC to break timestamp ties.
- Preserves existing response shapes and default page size.
- Adds regression coverage for a record behind 1,000 newer records, status updates, ownership, missing records and pagination validation.
- Forces unit/API tests onto temporary SQLite storage even when the developer configured a hosted database.
- Adds CI for Python 3.11/3.12 and JavaScript syntax checking.

Pagination is an API capability in this increment. Existing pages still display their default first page; UI pagination controls remain a follow-up. Offset pagination does not provide a snapshot when concurrent inserts occur.

## Release milestones and acceptance criteria

| Priority | Work | Acceptance criteria |
| --- | --- | --- |
| P0 | Safe staff provisioning | Public registration cannot grant staff access solely from a claimed email. Use verified identity plus an explicit privileged provisioning workflow. Test citizen/staff boundaries and existing-account migration. |
| P0 | Database integrity and migrations | Versioned migrations for both supported databases; PostgreSQL integration tests; concurrent status changes cannot create conflicting history. Test upgrade and rollback procedures using disposable databases. |
| P0 | Private-data controls | Explicit retention policy, export/deletion workflow, backup/restore verification, private evidence access and documented staff audit access. |
| P1 | Complete queue navigation | Citizen and staff pages expose pagination, empty/error/loading states, filters and stable sorting; older reports remain discoverable. |
| P1 | Service-request submission reliability | Add idempotency to service applications, reject conflicting retries and test simultaneous duplicate submissions on PostgreSQL. |
| P1 | Operations | Request IDs, structured logs without sensitive bodies, separate liveness/readiness checks, durable audit events and shared rate limiting suitable for multiple workers. |
| P1 | Browser validation | Automated sign-up, manual reporting, tracking and staff-update flows; keyboard navigation and mobile layout checks. |
| P2 | Measured AI quality | Versioned English/Hindi/Punjabi evaluation set; report category accuracy, extraction errors, fallback frequency and latency. AI suggestions remain editable and never perform government submissions. |
| P2 | Service guidance maintenance | Each guidance entry has an official source, review date and content owner. Keep appointments and welfare applications clearly marked as demonstration workflows. |

## Production gaps observed during this review

- Staff signup is now closed to privilege assignment. The operator runbook requires out-of-band verification, a password reset, explicit authorization and session revocation. Automatic email verification and MFA remain absent.
- Status transitions now use conditional updates and return 409 on a competing write; login and staff provisioning use account-row locks on PostgreSQL. Full client-side versioning and broader concurrency review remain.
- Startup creates tables directly; PostgreSQL schema upgrades are not managed by versioned migrations.
- The authentication limiter is process-local and does not coordinate across replicas.
- Citizen case lists and existing service-request pages remain bounded; UI pagination is incomplete.
- The baseline workflow suite uses SQLite. Additional staff-security and concurrent-update tests run on disposable PostgreSQL schemas in CI. Browser behavior and model accuracy still require separate evaluation.

These are source-review findings, not a completed penetration test or production certification.

## Definition of done for each change

1. A concrete user-visible behavior and acceptance criterion are documented.
2. Existing API clients remain compatible, or the migration is explicit.
3. Meaningful regression tests cover failure and authorization paths.
4. CI results are reviewed; missing coverage is stated accurately.
5. Deployment and data-migration consequences are documented.
6. Changes are reviewed in a pull request before merging or production rollout.

## Validation

From civicsathi-ai/:

~~~sh
python -m pip install -r requirements.txt
python -m pytest -q -p no:cacheprovider
node --check web/app.js
~~~

The CI workflow runs these checks on pull requests and pushes to main or codex/** branches. Do not supply production secrets or production database credentials to tests. Hosted database and browser integration coverage must be added before claiming release readiness.

## Second improvement: staff access and concurrent writes

See [staff access](staff-access.md) for required upgrade steps. Public signup creates citizens only; explicit operator approval resets credentials, revokes sessions and records durable authorization events. Old role flags fail closed. Malformed session cookies are treated as anonymous. Transactional login prevents a pre-approval password check from producing a surviving staff session. Conditional status updates reject competing writes without appending conflicting history. CI adds PostgreSQL 17 coverage using isolated schemas. General schema versioning, UI pagination, recovery and MFA remain outstanding.
