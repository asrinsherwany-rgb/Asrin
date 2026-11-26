# CivicCloud Kurdistan
A cloud-based smart community service platform. Working academic MVP, not an official government service. Seeded reports are fictional.

## Windows / VS Code
Extract ZIP, open the CivicCloud_Kurdistan folder in VS Code, then run these commands in Terminal:
```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```
Open http://127.0.0.1:8000 in the browser. Keep the terminal running. Python 3.11/3.12 recommended. On macOS/Linux use `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements.txt` and `.venv/bin/python app.py`.

## Clean-data mode (recommended for final project)
Double-click `START_CLEAN_WINDOWS.bat` or run `.venv\Scripts\python.exe start_clean.py` from the project folder after installing dependencies. The first launch prompts for a private administrator email and password. The clean instance starts with no fictional records; register a citizen through the website. It stores data separately in `data_clean/` and does not overwrite the sample instance. Stop any server using port 8000 before starting the other instance. This is a local pilot, not a public deployment.

## Sample-data mode
Click Sign in and enter one of these sample-instance accounts manually:
- Citizen: citizen@civiccloud.demo / CitizenDemo2026!
- Admin: admin@civiccloud.demo / AdminDemo2026!

1. Explore overview and regional map; filter governorate/category/status; toggle density circles.
2. Sign in as citizen, select Report an issue, pick district or map coordinate, enter description and photo, submit.
3. Open My reports, inspect history, confirm an issue once per account.
4. Sign out, sign in as admin, select the report, set priority and status, add note and optional after-repair photo.
5. Sign back in as citizen to see updated status, evidence and in-app notification. As administrator, open System status to inspect actual service configuration. Admin can export CSV.
6. Restart app to verify persistence. Local DB and photo files are in data/. Back up data/ before any reset. Never publish demo credentials.

## Map and language
Leaflet and OpenStreetMap street tiles require internet access. Attribution: https://www.openstreetmap.org/copyright. Tile policy: https://operations.osmfoundation.org/policies/tiles/. Offline fallback uses Natural Earth public-domain low-resolution country outlines (https://www.naturalearthdata.com/) and 26 approximate district/town centers across Erbil, Duhok, Sulaymaniyah and Halabja. Not official regional polygons or exhaustive gazetteer. Bounding box validation is not authoritative geofencing; the nearest listed center is suggested. To add verified administrative boundaries, obtain licensed GeoJSON from an authoritative source such as the Kurdistan Region Statistics Office (https://krso.gov.krd/en/statistics/map) and save to static/kurdistan-boundaries.geojson; the online map loads it automatically. English interface includes partial Sorani and Arabic navigation/headlines with RTL; forms and some messages remain English.

## Cloud architecture
Browser → FastAPI REST API → SQLAlchemy → SQLite (local) or PostgreSQL (cloud). Images → local object files or private S3-compatible OCI bucket. Password hashes, signed sessions, CSRF tokens, server-side role checks, private photo access and image re-encoding without EXIF. Public reports conceal free text and round coordinates. MVP security is not production certification.

### Docker + PostgreSQL
Install Docker, copy .env.example to .env, replace password with a strong URL-safe alphanumeric password and generate session secret (`python -c "import secrets; print(secrets.token_hex(32))"`). Run `docker compose up --build`, open http://127.0.0.1:8000. Named volumes persist database and files. `docker compose down` stops without deleting volumes. Local-only configuration.

### Oracle Cloud Infrastructure deployment
1. Create Linux compute/container host, private PostgreSQL service and private object bucket. Confirm costs before provisioning resources.
2. Configure least-privilege OCI customer secret key and S3-compatible endpoint (https://docs.oracle.com/en-us/iaas/Content/Object/Tasks/s3compatibleapi.htm). Set S3_BUCKET, S3_ENDPOINT, AWS_DEFAULT_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY and DATABASE_URL in deployment secrets. Never commit credentials.
3. Build Dockerfile and deploy behind TLS proxy/HTTPS ingress. Set DEMO_MODE=false, SESSION_SECRET=random secret, HTTPS_ONLY=true, ADMIN_EMAIL and ADMIN_PASSWORD. Use a persistent volume for local files if S3 disabled. Do not expose database publicly. Health check: /api/health.
4. Test submission, photo permissions and status updates against actual cloud services. Configure backups, monitoring and secret rotation. Before public use add moderation, rate limiting, email verification and recovery, privacy policies, accessibility review and municipal partner.

## Limitations
Cloud deployment and PostgreSQL/OCI services not provisioned or tested here. Local app works independently. Rule-based priority is not trained AI. Density view is count circles, not a statistical heatmap. Notifications are in-app only. No government integration, official administrative polygons or real cloud usage metrics. Demo statistics represent fictional incidents.

## Test result
Run `python tests/test_workflow.py`. Automated API workflow passed: registration, CSRF, report submission, image upload, privacy, duplicate vote prevention, role enforcement, administrator updates, notifications and persistence. JavaScript syntax checked. Full browser interaction and online tiles were not verified because the build environment blocks browser navigation and outbound requests. The Windows launcher START_WINDOWS.bat is an alternative to the terminal commands above.

## Professional interface revision
The public interface uses a compact map-first dashboard, functional labels, and no promotional or academic copy. Administration and system diagnostics appear only for administrator accounts. Sample records are explicitly marked; the clean-data instance has none. API workflow and clean-mode startup tests passed; browser navigation was blocked by the environment, so complete visual/browser testing remains outstanding.
