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

Tests use temporary SQLite storage. PostgreSQL integration, browser end-to-end behavior and real-world AI accuracy require separate validation.

## Release status

This remains a prototype. Before handling real resident data, prioritize verified staff provisioning, database migrations and concurrency, privacy controls, and operational monitoring. See the [release roadmap](civicsathi-ai/docs/professional-roadmap.md) for acceptance criteria.
