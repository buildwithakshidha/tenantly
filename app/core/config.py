from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEV_SECRET = "dev-only-insecure-secret-key-change-me"


class Settings(BaseSettings):
    app_name: str = "Tenantly"
    app_env: str = "development"
    secret_key: str = DEV_SECRET
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/tenantly"
    # Runtime connection as the restricted role (tenantly_app). Falls back to database_url.
    app_database_url: str | None = None
    redis_url: str = "redis://localhost:6379/0"
    access_token_expire_minutes: int = 60
    jwt_algorithm: str = "HS256"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("database_url", "app_database_url")
    @classmethod
    def use_psycopg_driver(cls, v: str | None) -> str | None:
        if v is None:
            return v
        # Neon/Render give "postgres://" or "postgresql://"; SQLAlchemy needs the driver named.
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            v = "postgresql+psycopg://" + v[len("postgresql://"):]
        return v

    @model_validator(mode="after")
    def require_real_secret_in_prod(self):
        if self.app_env == "production" and self.secret_key == DEV_SECRET:
            raise ValueError("SECRET_KEY must be set in production")
        return self


settings = Settings()
