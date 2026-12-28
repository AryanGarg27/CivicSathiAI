# CivicSathi AI

An independent Chandigarh civic-service prototype that helps residents prepare reports, review AI suggestions and track requests through a staff-managed workflow.

**No government submission or official acknowledgement occurs.**

## Current capabilities

- Individual accounts and private request tracking
- AI-assisted text intake and optional photo analysis, with manual fallback
- Citizen confirmation before complaint creation
- Staff review, status updates and request history
- Local SQLite and hosted PostgreSQL support

The application lives in `civicsathi-ai/` and uses FastAPI with a same-origin HTML/CSS/JavaScript frontend.

## Development

- [Setup and configuration](civicsathi-ai/README.md)
- [Professional scope, review findings and release milestones](civicsathi-ai/docs/professional-roadmap.md)
- [Staff provisioning and upgrade runbook](civicsathi-ai/docs/staff-access.md)
- [Architecture](civicsathi-ai/docs/architecture.md)
- [Deployment setup](civicsathi-ai/docs/deployment-vercel.md)
- [Privacy and safety](civicsathi-ai/docs/privacy-and-safety.md)

## Quality checks

GitHub Actions runs the Python tests on Python 3.11 and 3.12 and checks frontend JavaScript syntax. To run the same checks locally:

~~~sh
cd civicsathi-ai
python -m pip install -r requirements.txt
python -m pytest -q -p no:cacheprovider
node --check web/app.js
~~~

Baseline tests use temporary SQLite storage. CI also runs staff-security and concurrent-update regressions against PostgreSQL 17 in isolated temporary schemas. Locally, these PostgreSQL tests skip unless CIVICSATHI_TEST_POSTGRES_URL points to a disposable test database. Browser end-to-end behavior and real-world AI accuracy still require separate validation.

## Release status

This remains a prototype. Staff access now requires explicit operator provisioning, a password reset and session revocation; legacy staff accounts must be reviewed and re-provisioned on upgrade. Automatic email verification, MFA, versioned migrations, privacy controls and operational monitoring remain release priorities. See the [release roadmap](civicsathi-ai/docs/professional-roadmap.md) for acceptance criteria.
