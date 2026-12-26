from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api.auth import router as auth_router
from app.api.database import router as database_router
from app.api.iam import router as iam_router
from app.api.events import router as events_router
from app.api.applications import router as applications_router

app = FastAPI(
    title="Citadel",
    description="Centralized Identity and Access Management",
    version="0.1.0"
)

app.include_router(auth_router)
app.include_router(database_router)
app.include_router(iam_router)
app.include_router(events_router)
app.include_router(applications_router)


@app.exception_handler(RequestValidationError)
async def request_validation_error(_request: Request, exc: RequestValidationError):
    # Report where validation failed without returning submitted values.
    errors = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/")
async def root():
    return {
        "application": "Citadel",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy"
    }
