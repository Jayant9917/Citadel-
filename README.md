# AuthBridge

AuthBridge is a hands-on Python and FastAPI project that is growing into a centralized SAML 2.0 Identity Provider. The current milestone is complete: users can register, sign in, view their account, and sign out. SAML metadata, federation with a dummy application, and admin onboarding are upcoming milestones. See the [project specification](docs/AUTHBRIDGE_PROJECT_SPEC.md) for the roadmap.

## Run locally on Windows

You’ll need Python 3.12, Node.js 20.9 or newer, npm, and a PostgreSQL database such as Neon.

### 1. Set up the backend

From the repository root in PowerShell:

```powershell
py -3.12 -m venv authbridge/.venv
./authbridge/.venv/Scripts/python.exe -m pip install -r requirements.txt
```

If `authbridge/app/.env` doesn’t exist, copy [the example](authbridge/app/.env.example):

```powershell
Copy-Item authbridge/app/.env.example authbridge/app/.env
```

Edit `DATABASE_URL` in that file. Use the `postgresql+psycopg://` scheme with your actual database connection details. Keep the `.env` file out of Git.

```powershell
./authbridge/.venv/Scripts/python.exe -m alembic upgrade head
./authbridge/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir authbridge --reload
```

Alembic creates or upgrades the tables in the database configured by `DATABASE_URL`. Once FastAPI starts, open [Swagger UI](http://127.0.0.1:8000/docs), the [API health check](http://127.0.0.1:8000/health), or the [database health check](http://127.0.0.1:8000/database/health).

### 2. Start the frontend

Keep FastAPI running. In a second terminal, from the repository root:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open [http://localhost:3000](http://localhost:3000). It redirects to `/login`. Choose **Create an account** or go directly to [`/register`](http://localhost:3000/register).

Next.js forwards the authentication API requests to FastAPI at `http://127.0.0.1:8000`. If FastAPI is running on another port or host, set `AUTHBRIDGE_API_ORIGIN` in the frontend terminal before starting Next.js. Use `localhost` for the local frontend and HTTPS in deployment so the Secure session cookie works as intended.

## Authentication routes

| FastAPI route | What it does |
|---|---|
| `POST /auth/register` | Validates registration data, normalizes the email, and saves a user with an Argon2id password hash. Returns `201` when the account is created or `409` for a duplicate email. |
| `POST /auth/login` | Verifies the credentials, creates an IdP session, and returns the `authbridge_session` cookie. |
| `GET /auth/me` | Uses the cookie to find the active session and returns the user’s ID, name, and email. Returns `401` when the session is unavailable or invalid. |
| `POST /auth/logout` | Revokes the current session and expires its cookie. Send `Content-Type: application/json`. Success returns `204 No Content`. |

To follow the flow, register and sign in, then refresh `/account`. In **DevTools → Network**, select `GET /auth/me` and inspect the cookie in the request headers. Click **Sign out**, then reopen `/account`. The expected result is a `401` from `/auth/me` and a redirect to login.

## How the code fits together

- [Frontend](frontend/app) contains the Next.js registration, login, and account pages.
- [API routes](authbridge/app/api/auth.py) receive requests. Pydantic validates the input, and FastAPI’s `Depends()` provides the database session or the current user.
- [Services](authbridge/app/services) handle registration and login, while [repositories](authbridge/app/repositories) query and update the database.
- [Models](authbridge/app/models) define `users` and `idp_sessions`, and [Alembic migrations](alembic/versions) apply those schemas. The foreign key `idp_sessions.user_id → users.id` allows one user to have multiple sessions. PostgreSQL stores a hash of each session token, and the browser holds the token in an HTTP-only cookie.

## Generate a local SAML signing certificate

This step prepares the files for federation. You can run the current authentication routes without them. From the repository root after installing the Python dependencies:

```powershell
./authbridge/.venv/Scripts/python.exe ./scripts/generate_saml_certificate.py
```

The script uses Python’s `cryptography` library, so the OpenSSL command-line tool is optional. Choose and confirm a passphrase at the prompt. The script refuses to overwrite existing signing files and prints the public certificate’s SHA-256 fingerprint.

| File | Purpose |
|---|---|
| `keys/authbridge-signing.key` | Encrypted RSA private key. AuthBridge will use it to sign SAML messages. Keep it and its passphrase private. |
| `keys/authbridge-signing.crt` | Self-signed public certificate for the local demo. The future metadata endpoint will publish it so the dummy app can verify AuthBridge’s signatures. |

The `keys/` directory is ignored by Git. Keep the passphrase outside the repository. The SAML signing certificate serves a separate purpose from the website’s HTTPS certificate.

## Run the tests

From the repository root:

```powershell
./authbridge/.venv/Scripts/python.exe -m pip install pytest httpx
$env:PYTHONPATH = "authbridge"
./authbridge/.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
```

The authentication tests use isolated SQLite databases. To check the frontend production build, run `npm.cmd run build` from `frontend`.
