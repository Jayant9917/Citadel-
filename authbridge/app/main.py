from fastapi import FastAPI
from app.api.auth import router as auth_router
from app.api.database import router as database_router

app = FastAPI(
    title="AuthBridge",
    description="Centralized Identity and Access Management",
    version="0.1.0"
)

app.include_router(auth_router)
app.include_router(database_router)


@app.get("/")
async def root():
    return {
        "application": "AuthBridge",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy"
    }