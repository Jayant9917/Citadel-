from pathlib import Path
from pydantic import Field

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from pydantic import AnyHttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    DATABASE_URL: str
    CITADEL_SAML_ENTITY_ID: str = "urn:citadel:idp:local"
    CITADEL_SAML_SSO_URL: AnyHttpUrl = "http://localhost:8000/api/iam/login"
    CITADEL_SAML_CERTIFICATE_PATH: Path = Path("keys/citadel-signing.crt")
    CITADEL_SAML_PRIVATE_KEY_PATH: Path = Path("keys/citadel-signing.key")
    CITADEL_SAML_PRIVATE_KEY_PASSPHRASE: SecretStr | None = None
    CITADEL_LOGIN_PAGE_URL: AnyHttpUrl = "http://localhost:3000/login"
    CITADEL_APP_EVENT_TOKENS: dict[str, SecretStr] = Field(default_factory=dict)

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
    )


settings = Settings()


engine = create_engine(settings.DATABASE_URL, hide_parameters=True)


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
