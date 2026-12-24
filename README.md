# Citadel

Citadel hosts AuthBridge, a FastAPI project building a centralized SAML 2.0 identity provider. See the [project specification](docs/AUTHBRIDGE_PROJECT_SPEC.md) for the architecture and roadmap.

## Run locally

From the repository root, create a Python 3.12 virtual environment and install the dependencies with PowerShell.

```powershell
py -3.12 -m venv authbridge/.venv
./authbridge/.venv/Scripts/python.exe -m pip install -r requirements.txt
```

On a fresh clone, copy `authbridge/app/.env.example` to `authbridge/app/.env` and set `DATABASE_URL` to your PostgreSQL connection URL using the `postgresql+psycopg://` scheme. The local `.env` is ignored by Git.

Start the API from `authbridge/app`, where the settings loader reads `.env`.

```powershell
Set-Location authbridge/app
../.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir .. --reload
```

Open [the health endpoint](http://127.0.0.1:8000/health) to check that the API is running.
