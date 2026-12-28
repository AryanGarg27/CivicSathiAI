# Architecture

FastAPI serves separate home, services, open-ended AI intake, senior-friendly nearby-help, application intake, report, track, account, sign-in, sign-up and staff pages. Plain HTML/CSS/JavaScript runs same-origin; there is no frontend build.

## Accounts and authorization

Registration enforces a unique case-insensitive email and a scrypt password hash. Login creates a random opaque 14-day session cookie marked HTTP-only and SameSite=Lax; the cookie becomes Secure on HTTPS. SQLite stores only the SHA-256 digest of the session token. Logout revokes the record. A small per-process per-IP limiter slows sign-up and password guessing.

Public registration always assigns citizen. Effective staff access requires both a staff role and an explicit staff_authorizations record. An operator provisions or revokes access with python -m app.staff after verifying the person and exact account out of band. Grants reset the password, invalidate all existing sessions, and persist an audit event in the same transaction. Legacy role flags are treated as citizen until reviewed and provisioned. STAFF_EMAILS is ignored. See [staff access](staff-access.md). Citizen request creation, AI intake and status lookup require a session. Cases, service requests and photo reads check owner IDs; staff can review and update both request queues. One status endpoint serves complaint/AI-intake IDs and service-request IDs, returning a limited status history. Existing pre-account cases remain unassigned and visible only to staff.

## AI intake

Open-ended text intake uses hosted Gemma 4 by default to suggest a category, summary and matching service. Citizens review and explicitly confirm before SQLite stores the request and assigns a tracking number. The senior-friendly page uses browser speech recognition where available and text-to-speech for status read-out. Browser geolocation is used only to build a Google Maps search link; coordinates are not sent to the CivicSathi backend or stored. Photo upload sends a normalized, metadata-free image to the Gemini API. When hosted AI is unavailable, the deterministic text fallback is clearly labeled.

## Database and deployment

SQLite stores users, sessions, complaint cases, service requests, both request histories and photo evidence. GMSH-16 appointment preferences, social-welfare intake and horticulture requests are prototype workflows; no official system is contacted, and the prototype does not book appointments or decide eligibility. `DB_PATH` selects the file. On Railway the app defaults to `RAILWAY_VOLUME_MOUNT_PATH/civicsathi.db`. Run one app replica with a persistent volume mounted at `/data`; SQLite does not support this app's multi-replica deployment model. Back up the volume before production changes. This supports a hackathon demo, not a high-availability civic production service.

## Safety and privacy

Same-origin writes are enforced. Case data and images require user ownership or staff role. Audit entries omit complaint text, photos, password hashes, session tokens and API keys. Upstream error details are sanitized. Google receives consented image/text inputs for inference. No municipal system is contacted.

## Transaction safety

Login locks the account while verifying its password and inserting the session, so concurrent approval or revocation cannot leave a pre-approval login with staff access. Registration inserts its initial session in the account-creation transaction. Staff changes lock the account on PostgreSQL and revoke existing sessions atomically with the authorization and durable audit event.

Case and service status updates condition their UPDATE on the status that was read. A competing change returns HTTP 409 and writes no history. This prevents concurrent writes based on the same observed status; it is not client-side versioning and does not detect a stale browser view that submits a still-valid transition. PostgreSQL concurrency tests use isolated temporary schemas.
