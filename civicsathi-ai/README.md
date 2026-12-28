# CivicSathi AI — Chandigarh civic service companion

A multi-page civic service application with individual accounts, open-ended AI request intake, voice input, trackable GMSH-16 appointment requests, social-welfare application intake, horticulture requests, nearby Sampark Centre assistance, SQLite persistence and a staff status queue.

**Independent prototype, not an official municipal service.** No municipal submission or government integration occurs. Google-hosted Gemma performs AI inference over the internet; the web application and database run on your laptop.

## Run on Windows

From this project folder, in PowerShell:

```powershell
.\run.ps1
```

The launcher uses `.venv`, installs requirements and creates `.env` if missing. It preserves existing AI settings. Open [CivicSathi](http://127.0.0.1:8000).

Before starting, set `GEMINI_API_KEY` in that same PowerShell session or in the local `.env` file. Do not commit or share your key. Existing environment variables take precedence over `.env`. If a server is already running on port 8000, stop it with Ctrl+C first, or use `./run.ps1 -Port 8001`.

If PowerShell does not allow running scripts, run these commands directly:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\configure_local.py
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Restart the server after changing `.env`. No Ollama process or model download is needed with the defaults.

## Configuration

| Setting | Purpose / default |
| --- | --- |
| `GEMINI_API_KEY` | Google AI Studio API key; required for hosted AI |
| `TEXT_PROVIDER` | `google-gemma` (default) or `ollama`; overrides legacy `MODEL_PROVIDER` |
| `GEMMA_TEXT_MODEL` | `gemma-4-26b-a4b-it` |
| `GEMMA_VISION_MODEL` | `gemma-4-26b-a4b-it`; `gemma-4-31b-it` can also be configured |
| `OLLAMA_URL`, `OLLAMA_MODEL` | Optional local text provider; localhost:11434, gemma3:1b |
| `DB_PATH` | `./civicsathi.db` |
| `POSTGRES_URL` / `DATABASE_URL` | Persistent PostgreSQL connection for Vercel or another hosted runtime |
| `AUDIT_LOG_PATH` | `./logs/audit.jsonl` |

The health banner reports whether a key is configured, not whether the provider is reachable or has quota. `/api/health` never returns credentials. Photo analysis uses the Gemini API directly; the older OpenRouter and Gemini adapter files are retained for reference but are not part of the active workflow.

## Demo walkthrough

The judge pitch, demo sequence, and likely Q&A are in [docs/hackathon-pitch.md](docs/hackathon-pitch.md).

1. Create an account at **Sign up** or sign in at **Sign in**. Browse the home page and **Services** without signing in; applications, reports, tracking and account details require your account.
2. For photos, agree to Google processing and local evidence storage. **Prepare complaint draft** analyzes the photo automatically. **Analyze photograph** lets you inspect findings first.
3. Review the summary and category, then tap the map to mark where the issue occurred or use your current location. The selected area and coordinates are inserted into the complaint location; check them before submitting. A photo alone cannot supply the location. Unrelated images are categorized `other` and must not be forced into a complaint.
4. Check the suggested service and possible duplicates. Recheck after editing. Confirm the details, then **Create demo case**. Keep the tracking ID private.
5. Staff members use the same sign-in page. An operator must provision their account using the [staff access runbook](docs/staff-access.md); signup alone never grants staff access. Staff can move cases to **Under review**, **In progress** and **Resolved**; resolution or rejection requires a note.
6. From **Ask CivicSathi**, type or dictate a request without choosing a category. Review the AI's suggested category, service and summary before saving. Every confirmed request is stored in your account database and receives a tracking number.
7. On **Nearby help**, allow location access or type your area to open Sampark Centre results in Maps. The browser passes location to Maps only if you open its link; CivicSathi does not store coordinates. Enter a tracking number to see a request's status and history, or have it read aloud. The page links to official centre and holiday information and the e-Sampark helpline.
8. From **Services**, you can still start GMSH-16 appointment preferences, senior-citizen/disability/pension requests, or horticulture requests. Requests are saved to your account and can be tracked on **Track**. Staff can update status in **Staff**.

Health and social-welfare service names are grounded in Chandigarh e-Sampark's published service list. The directory also opens Chandigarh Sampark Centre map results and links to official centre information. These forms are a local demo intake only: they do not book a hospital visit, verify eligibility, accept official documents or submit anything to a government system. Use e-Sampark to confirm live requirements, fees, holidays and centres.

When AI is unavailable, photos remain attachable and text intake uses a clearly labeled keyword fallback. No fake AI result or official success is reported. Photo findings are schema-validated and never independently submit cases. One photo-assisted draft uses one vision call rather than requiring a second text model call.

## Validation

```powershell
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
node --check web/app.js
```

The suite isolates the database and logs and covers the image-to-case workflow, provider failures, upload validation, consent, status transitions, persistence and migration. It does not measure real-world image accuracy. Re-run it after the account-system changes before relying on those changes for a live deployment.

A live smoke test on 23 October 2026 used the running server's Google API key and `gemma-4-26b-a4b-it`; a blank synthetic image returned a validated `other` classification. This proves that the provider integration works, not that civic-photo accuracy has been benchmarked. See [evaluation protocol](docs/evaluation.md) for the required labeled-image evaluation.

## Staff access

Public registration always creates a citizen. Use [the staff provisioning and upgrade runbook](docs/staff-access.md) to approve or revoke staff from a trusted operator environment. Approval resets the password and invalidates existing sessions; revocation invalidates sessions too. Existing staff accounts must be reviewed and re-provisioned after upgrading. No automatic email verification is implemented.

## Accounts and stored data

Visitors can browse the home page and service directory without an account. Reporting, image analysis, service applications, account pages and tracking require sign-in. Each account has a unique, case-insensitive email and a scrypt password hash. Login sessions use random opaque, HTTP-only, same-site cookies and are stored by hash in SQLite. Passwords and session tokens are never stored as plain text. Sign-up and sign-in have basic per-IP attempt limits.

Each complaint and service request belongs to its creator. Citizens can view only their own requests, photos and history; authorized staff can view the queues and record status updates. Local runs use SQLite; Vercel uses PostgreSQL for users, sessions, cases, service requests and histories. A unified tracking lookup works for both `DEMO-…` and `SRV-…` IDs while enforcing account ownership. Existing complaints from before account support remain available to staff but are not assigned to a citizen automatically. Back up `civicsathi.db` before manual migration.

## Deploy on Vercel

Vercel runs the FastAPI app as serverless Python functions. SQLite is kept for local development; Vercel deployments require a persistent Postgres database because function filesystems are ephemeral. See [Vercel deployment setup](docs/deployment-vercel.md) for the project root, database integration, environment variables and persistence check. The app refuses to start on Vercel if no Postgres URL is configured.

## Prepare a live Railway deployment

The Docker image listens on Railway's injected `PORT` and uses a mounted volume for SQLite. Deploy as a **single replica** and attach a persistent volume at `/data`. Configure `/api/health` as the health check and generate an HTTPS public domain. Set these runtime variables in Railway's private Variables settings:

| Variable | Value |
| --- | --- |
| `GEMINI_API_KEY` | Google AI Studio key |
| `TEXT_PROVIDER` | `google-gemma` |
| `GEMMA_TEXT_MODEL` | `gemma-4-26b-a4b-it` |
| `GEMMA_VISION_MODEL` | `gemma-4-26b-a4b-it` |
| `DB_PATH` | `/data/civicsathi.db` |
| `AUDIT_LOG_PATH` | `/data/audit.jsonl` |

The `.env` file is excluded from Docker and Git. Never put API keys in source code. Before inviting judges, verify HTTPS, sign up with a test citizen account, submit a test report, sign out, and verify staff access using an explicitly provisioned account. Railway documents its [persistent volumes](https://docs.railway.com/volumes).

The application source is in [AryanGarg27/CivicSathiAI](https://github.com/AryanGarg27/CivicSathiAI), in `civicsathi-ai/`. Vercel deployment requires connecting a persistent PostgreSQL database first; see [deployment setup](docs/deployment-vercel.md). Deployment still needs to be completed from an account with access to the hosting project. Do not send API keys or account passwords in chat.

## Docker (optional; not needed on a low-memory laptop)

```powershell
docker compose up --build
```

Create `.env` first. This starts only the application and uses hosted Gemma. SQLite and audit logs use a named volume. The bind address is localhost. The Docker build excludes secrets, local databases and `.venv`.

## Scope and limits

- Service descriptions and portal links are provisional, not verified current procedures or fees.
- Duplicate matching is lexical, bounded to the latest 1,000 cases, with a different-sector exclusion. It is not multilingual semantic deduplication.
- Photos are decoded, resized to a 1280-pixel longest edge, and re-encoded without metadata. Unsubmitted uploads older than 24 hours are cleaned on startup and subsequent uploads. Attached photos persist with cases.
- The complaint map uses Leaflet with OpenStreetMap tiles and reverse geocoding. A selected pin is sent to OpenStreetMap's reverse lookup and its area plus coordinates are stored as the request location. Manual location entry remains available if the map or network is unavailable.
- Citizens must be signed in and owner checks protect their cases and photos. Staff access requires an explicit database authorization record created by an operator after out-of-band verification and a password reset. `STAFF_EMAILS` is ignored; legacy role flags do not grant access. See [staff access](docs/staff-access.md).
- Google HTTP 500/502/503/504 errors receive one automatic retry. Quota and authorization errors are not retried; the UI reports the failure and allows manual continuation. Before handling real residents, add account recovery, email verification, deletion/export controls, stronger edge rate limits, backups and a privacy review.
- Existing SQLite cases are preserved through additive migrations. Back up `civicsathi.db` before moving or deploying the app.

See [architecture](docs/architecture.md) and [privacy](docs/privacy-and-safety.md).

