# Local development

## Run locally on Windows

You’ll need Python 3.12, Node.js 20.9 or newer, npm, and a PostgreSQL database such as Neon.

### 1. Set up the backend

From the repository root in PowerShell:

```powershell
py -3.12 -m venv citadel/.venv
./citadel/.venv/Scripts/python.exe -m pip install -r requirements.txt
```

If `citadel/app/.env` doesn’t exist, copy [the example](../citadel/app/.env.example):

```powershell
Copy-Item citadel/app/.env.example citadel/app/.env
```

Edit `DATABASE_URL` in that file. Use the `postgresql+psycopg://` scheme with your actual database connection details. Keep the `.env` file out of Git.

```powershell
./citadel/.venv/Scripts/python.exe -m alembic upgrade head
./citadel/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir citadel --reload
```

Alembic creates or upgrades the tables in the database configured by `DATABASE_URL`. Once FastAPI starts, open [Swagger UI](http://127.0.0.1:8000/docs), the [API health check](http://127.0.0.1:8000/health), or the [database health check](http://127.0.0.1:8000/database/health).

### 2. Start the frontend

Keep FastAPI running. In a second terminal, from the repository root:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open [http://localhost:3000](http://localhost:3000) to register. After creating an account, Citadel takes you to login and then to **Sign-in activity**, where you can see the registered applications. If you have an account already, choose **Sign in**. Use **Account** in the top-right to view your profile or sign out.

Next.js forwards the authentication API requests to FastAPI at `http://127.0.0.1:8000`. If FastAPI is running on another port or host, set `CITADEL_API_ORIGIN` in the frontend terminal before starting Next.js. Use `localhost` for the local frontend and HTTPS in deployment so the Secure session cookie works as intended.

## Authentication routes

| FastAPI route | What it does |
|---|---|
| `POST /auth/register` | Validates registration data, normalizes the email, and saves a user with an Argon2id password hash. Returns `201` when the account is created or `409` for a duplicate email. |
| `POST /auth/login` | Verifies the credentials, creates an IdP session, and returns the `citadel_session` cookie. |
| `GET /auth/me` | Uses the cookie to find the active session and returns the user’s ID, name, and email. Returns `401` when the session is unavailable or invalid. |
| `POST /auth/logout` | Revokes the current session and expires its cookie. Send `Content-Type: application/json`. Success returns `204 No Content`. |

To follow the flow, register and sign in, then refresh `/account`. In **DevTools → Network**, select `GET /auth/me` and inspect the cookie in the request headers. Click **Sign out**, then reopen `/account`. The expected result is a `401` from `/auth/me` and a redirect to login.

## How the code fits together

| Folder | Purpose |
|---|---|
| `citadel/app/` | FastAPI routes, models, repositories, services, and SAML handling. |
| `frontend/` | Next.js and React pages for registration, login, activity, and account. |
| `alembic/` | Database migrations. Run Alembic from the repository root. |
| `examples/saml-sp/` | [Shared Express SAML demo](../examples/saml-sp/README.md) with separate App C and App D profiles. |
| `scripts/` | Local setup helpers, including the signing certificate generator. |
| `tests/` | Backend tests for authentication, federation, and application activity. |
| `docs/` | Architecture and project specification. |

- [Frontend](../frontend/app) contains the Next.js registration, login, and account pages.
- [API routes](../citadel/app/api/auth.py) receive requests. Pydantic validates the input, and FastAPI’s `Depends()` provides the database session or the current user.
- [Services](../citadel/app/services) handle registration and login, while [repositories](../citadel/app/repositories) query and update the database.
- [Models](../citadel/app/models) map Python objects to database tables, and [Alembic migrations](../alembic/versions) apply schema changes.
- [Session helpers](../citadel/app/core/session.py) define the cookie name and lifetime and hash the session token.

## Generate a local SAML signing certificate

This step prepares the files for federation. You can run the current authentication routes without them. From the repository root after installing the Python dependencies:

```powershell
./citadel/.venv/Scripts/python.exe ./scripts/generate_saml_certificate.py
```

The script uses Python’s `cryptography` library, so the OpenSSL command-line tool is optional. Choose and confirm a passphrase at the prompt. The script refuses to overwrite existing signing files and prints the public certificate’s SHA-256 fingerprint.

| File | Purpose |
|---|---|
| `keys/citadel-signing.key` | Encrypted RSA private key. Citadel will use it to sign SAML messages. Keep it and its passphrase private. |
| `keys/citadel-signing.crt` | Self-signed public certificate for the local demo. The metadata endpoint publishes it so the dummy app can configure signature verification. |

The `keys/` directory is ignored by Git. Keep the passphrase outside the repository. The SAML signing certificate serves a separate purpose from the website’s HTTPS certificate.

## View SAML metadata

With FastAPI running, open [http://localhost:8000/api/iam/metadata](http://localhost:8000/api/iam/metadata). The XML describes Citadel as an Identity Provider and includes the configured Entity ID, public signing certificate, and SSO URL using the HTTP-Redirect binding. The route returns `503` if the certificate file is missing, unreadable, or invalid.

Override `CITADEL_SAML_ENTITY_ID`, `CITADEL_SAML_SSO_URL`, and `CITADEL_SAML_CERTIFICATE_PATH` in `citadel/app/.env` as needed. Relative certificate paths resolve from the repository root.

## Register a test app and configure SAML sign-in

From the repository root, apply the migration:

```powershell
./citadel/.venv/Scripts/python.exe -m alembic upgrade head
Set-Location citadel
./.venv/Scripts/python.exe -m app.commands.register_application --name "App C" --entity-id "urn:citadel:app-c" --acs-url "http://localhost:4000/api/iam/callback"
```

Set `CITADEL_SAML_PRIVATE_KEY_PASSPHRASE` in your local ignored `citadel/app/.env` to the passphrase you chose when generating the key. Restart FastAPI and Next.js after configuring the signing key and login rewrite.

App C sends an unsigned SAML `AuthnRequest` through HTTP-Redirect to `GET /api/iam/login`. Its destination is the SSO endpoint listed in Citadel’s metadata. Citadel checks the issuer, request ID, timestamp, destination, and callback configuration. It returns a signed assertion with name, email, and user ID, which the browser POSTs to the registered ACS. Each request ID can be used once within its validity window.

### Run Application C

Keep Citadel’s FastAPI and Next.js servers running. In a third PowerShell terminal, from the repository root:

```powershell
Set-Location examples/saml-sp
npm.cmd ci
npm.cmd start
```

Open [http://localhost:4000](http://localhost:4000) and click **Sign in with Citadel**. Citadel prompts for credentials if the browser has no central session. The browser then POSTs to App C’s `/api/iam/callback`. App C validates the signed assertion and sets its own cookie before displaying the signed-in user. Use `localhost` consistently for this loopback demo.

App C loads only the public certificate at `keys/citadel-signing.crt`. You can override that path with `CITADEL_IDP_CERT_PATH`, the expected issuer with `CITADEL_IDP_ENTITY_ID`, and the sign-in URL with `CITADEL_IDP_ENTRY_POINT`. The app uses in-memory sessions for local testing.

### Verify Single Sign-On with Application D

Register the second Service Provider from `D:\2026\citadel` or your clone's `citadel` directory:

```powershell
./.venv/Scripts/python.exe -m app.commands.register_application --name "App D" --entity-id "urn:citadel:app-d" --acs-url "http://localhost:4001/api/iam/callback"
```

In another terminal, run `npm.cmd run start:app-d` from `examples/saml-sp`. Sign into [App C](http://localhost:4000) first. In the same browser profile, open [App D](http://localhost:4001) and click **Sign in with Citadel**. An active Citadel session lets App D sign in without a second password prompt. Each app validates its own SAML response and uses a distinct local cookie.

The SAML tests exercise the request, central login, form response, signature, and replay checks locally with a temporary certificate. Run them with `pytest tests/test_saml_login.py` using the test setup below.

## View callback activity in Citadel

Run `./citadel/.venv/Scripts/python.exe -m alembic upgrade head` from the repository root. Set `CITADEL_APP_EVENT_TOKENS` in `citadel/app/.env` to a JSON object keyed by app Entity ID, as shown in `citadel/app/.env.example`. Use a different random token for each app. For each demo server, set `APP_C_EVENT_TOKEN` or `APP_D_EVENT_TOKEN` in its own terminal to the corresponding token before starting it. Restart FastAPI and Next.js.

Start a fresh sign-in from an app’s `/api/iam/login`. After the callback verifies the SAML assertion and saves the local session, the demo server sends `POST /api/v1/events/login` to Citadel. The app page shows whether Citadel acknowledged the report. Open [Sign-in activity](http://localhost:3000/activity) or follow **View sign-in activity** from your account. Click **Refresh** to reload your reports. The table shows confirmed sign-ins received since reporting was enabled.

## Centralized logout

`POST /api/iam/logout` accepts the Citadel session cookie with `Content-Type: application/json`. It revokes that session, clears its cookie, and returns `202 Accepted` with an operation ID and the number of pending app sessions. Citadel records only open app sessions linked to that central sign-in. Sessions recorded before migration `006` lack this link and require a fresh app sign-in to be tracked.

Choose **Sign out across apps** from the account page. The local demo uses a loopback back-channel POST with a Citadel-signed SAML LogoutRequest and an application credential. Citadel checks the returned XML against the request ID, app issuer and result, and records delivery outcomes independently. This demo transport uses correlated unsigned replies over direct loopback. Signed responses and interoperable SLO delivery for external Service Providers are pending. The demo apps' **Sign out** buttons continue to use application-local logout.

## Admin application onboarding

Apply the latest migration. Register a regular account first, then run this from the `citadel` directory using the email of the account you want to promote:

```powershell
./.venv/Scripts/python.exe -m app.commands.grant_admin --email "admin@example.test"
```

Open [Application administration](http://localhost:3000/admin/applications). Register an application with its name, Entity ID, and ACS URL. The dashboard lists active and disabled registrations. A disabled app is hidden from the user catalog and cannot start a new Citadel SAML sign-in. Privilege changes are checked by the API on each request.

## Run the tests

To test local sign-out, apply the latest migration and sign into both demo apps. Click **Sign out** in App C. That tab returns to Citadel’s activity page, where the reported logout appears as a **Logout successful** row. Refresh App D to confirm it remains signed in.

From the repository root:

```powershell
./citadel/.venv/Scripts/python.exe -m pip install pytest httpx
$env:PYTHONPATH = "citadel"
./citadel/.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
```

The authentication tests use isolated SQLite databases. To check the frontend production build, run `npm.cmd run build` from `frontend`.
