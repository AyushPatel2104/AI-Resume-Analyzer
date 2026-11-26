from functools import lru_cache

from typing import Literal

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_PLACEHOLDER = "dev-only-insecure-jwt-secret-do-not-use-in-production"

_AUTH_COOKIE_SAMESITE = Literal["lax", "strict", "none"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI Resume Analyzer API"
    debug: bool = False
    port: int = 8000
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"

    jwt_secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60 * 24 * 7
    csrf_token_expire_minutes: int = 60 * 24 * 7
    csrf_enforcement_enabled: bool = True

    auth_cookie_name: str = "access_token"
    auth_cookie_httponly: bool = True
    auth_cookie_secure: bool | None = Field(default=None)
    auth_cookie_samesite: _AUTH_COOKIE_SAMESITE = "lax"
    auth_cookie_path: str = "/"
    auth_cookie_domain: str | None = None

    database_url: str = "sqlite:///./data/resume_analyzer.db"
    db_pool_size: int = 2
    db_max_overflow: int = 2

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    max_upload_bytes: int = 5 * 1024 * 1024
    allowed_extensions: str = ".pdf,.docx"

    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str | None = None

    upload_dir: str = "./data/uploads"
    storage_backend: str = "local"
    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    supabase_storage_bucket: str | None = None
    supabase_storage_timeout_seconds: float = 30.0

    rate_limit_enabled: bool = True
    rate_limit_auth_per_minute: int = 20
    rate_limit_upload_per_minute: int = 15
    rate_limit_analyze_per_minute: int = 20
    rate_limit_job_import_per_minute: int = 10
    rate_limit_career_assistant_per_minute: int = 40

    max_job_description_chars: int = 100_000
    job_url_max_response_bytes: int = 2 * 1024 * 1024
    job_url_timeout_seconds: float = 10.0
    job_url_max_redirects: int = 3

    semantic_model_enabled: bool = False
    semantic_model_name: str = "all-MiniLM-L6-v2"
    semantic_cache_max_entries: int = 256

    match_weight_skill: float = 0.22
    match_weight_semantic: float = 0.14
    match_weight_text_similarity: float = 0.10
    match_weight_experience: float = 0.14
    match_weight_education: float = 0.08
    match_weight_project: float = 0.08
    match_weight_seniority: float = 0.06
    match_weight_required_coverage: float = 0.12
    match_weight_preferred_coverage: float = 0.04
    match_weight_keyword: float = 0.12

    resume_health_weight_completeness: float = 0.18
    resume_health_weight_structure: float = 0.14
    resume_health_weight_content: float = 0.12
    resume_health_weight_skills: float = 0.14
    resume_health_weight_experience: float = 0.16
    resume_health_weight_projects: float = 0.08
    resume_health_weight_parsing: float = 0.10
    resume_health_weight_impact: float = 0.08

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_extension_set(self) -> set[str]:
        return {e.strip().lower() for e in self.allowed_extensions.split(",") if e.strip()}

    @field_validator("csrf_token_expire_minutes")
    @classmethod
    def _validate_csrf_token_expire_minutes(cls, value: int) -> int:
        if value < 1:
            raise ValueError("CSRF_TOKEN_EXPIRE_MINUTES must be at least 1")
        return value

    @model_validator(mode="after")
    def _validate_csrf_not_longer_than_jwt(self) -> "Settings":
        if self.csrf_token_expire_minutes > self.jwt_access_token_expire_minutes:
            raise ValueError(
                "CSRF_TOKEN_EXPIRE_MINUTES must not exceed JWT_ACCESS_TOKEN_EXPIRE_MINUTES"
            )
        return self

    @field_validator("auth_cookie_samesite", mode="before")
    @classmethod
    def _normalize_auth_cookie_samesite(cls, value: object) -> str:
        if value is None:
            return "lax"
        normalized = str(value).strip().lower()
        if normalized not in {"lax", "strict", "none"}:
            raise ValueError("AUTH_COOKIE_SAMESITE must be one of: lax, strict, none")
        return normalized

    @field_validator("auth_cookie_path", mode="before")
    @classmethod
    def _normalize_auth_cookie_path(cls, value: object) -> str:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "/"
        path = str(value).strip()
        if not path.startswith("/"):
            raise ValueError("AUTH_COOKIE_PATH must start with '/'")
        return path

    @field_validator("auth_cookie_domain", mode="before")
    @classmethod
    def _normalize_auth_cookie_domain(cls, value: object) -> str | None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        domain = str(value).strip()
        if "*" in domain:
            raise ValueError("AUTH_COOKIE_DOMAIN must not contain wildcards")
        return domain

    @property
    def auth_cookie_secure_resolved(self) -> bool:
        if self.auth_cookie_secure is not None:
            return self.auth_cookie_secure
        return not self.debug

    @property
    def auth_cookie_max_age_seconds(self) -> int:
        return int(self.jwt_access_token_expire_minutes) * 60

    @property
    def jwt_secret(self) -> str:
        if self.jwt_secret_key:
            return self.jwt_secret_key
        if self.debug:
            return _DEV_JWT_PLACEHOLDER
        raise RuntimeError("JWT_SECRET_KEY is required when DEBUG=false")

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    def _validate_production_database_url(self) -> None:
        url = (self.database_url or "").strip()
        if url.startswith("sqlite"):
            raise ValueError(
                "DATABASE_URL must be PostgreSQL when DEBUG=false. "
                "SQLite is allowed for local development only (DEBUG=true)."
            )
        if not url.startswith("postgresql"):
            raise ValueError(
                "DATABASE_URL must use a postgresql:// or postgresql+psycopg2:// URL when DEBUG=false."
            )
        try:
            from sqlalchemy.engine.url import make_url

            parsed = make_url(url)
        except Exception as exc:
            raise ValueError("DATABASE_URL is not a valid SQLAlchemy database URL.") from exc
        if not parsed.drivername.startswith("postgresql"):
            raise ValueError("DATABASE_URL must use a PostgreSQL driver when DEBUG=false.")
        if not parsed.host:
            raise ValueError("DATABASE_URL must include a database host when DEBUG=false.")
        if not parsed.database:
            raise ValueError("DATABASE_URL must include a database name when DEBUG=false.")
        if self.db_pool_size < 1 or self.db_max_overflow < 0:
            raise ValueError("DB_POOL_SIZE must be at least 1 and DB_MAX_OVERFLOW must be non-negative.")

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.debug:
            return self
        secret = self.jwt_secret_key
        if not secret or len(secret) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters when DEBUG=false")
        if "*" in self.cors_origin_list:
            raise ValueError("CORS_ORIGINS must not include '*' when DEBUG=false")
        if not self.cors_origin_list:
            raise ValueError("CORS_ORIGINS must list at least one frontend origin when DEBUG=false")
        if not self.auth_cookie_httponly:
            raise ValueError("AUTH_COOKIE_HTTPONLY must be true when DEBUG=false")
        if not self.auth_cookie_secure_resolved:
            raise ValueError("AUTH_COOKIE_SECURE must be true when DEBUG=false")
        if self.auth_cookie_samesite not in {"lax", "strict", "none"}:
            raise ValueError("AUTH_COOKIE_SAMESITE must be lax, strict, or none when DEBUG=false")
        if self.auth_cookie_domain and "*" in self.auth_cookie_domain:
            raise ValueError("AUTH_COOKIE_DOMAIN must not contain wildcards when DEBUG=false")
        if not self.csrf_enforcement_enabled:
            raise ValueError("CSRF_ENFORCEMENT_ENABLED must be true when DEBUG=false")
        self._validate_production_database_url()
        if (self.storage_backend or "local").strip().lower() == "supabase":
            if not (self.supabase_url or "").strip():
                raise ValueError("SUPABASE_URL is required when STORAGE_BACKEND=supabase and DEBUG=false")
            if not (self.supabase_service_role_key or "").strip():
                raise ValueError("SUPABASE_SERVICE_ROLE_KEY is required when STORAGE_BACKEND=supabase and DEBUG=false")
            if not (self.supabase_storage_bucket or "").strip():
                raise ValueError("SUPABASE_STORAGE_BUCKET is required when STORAGE_BACKEND=supabase and DEBUG=false")
        return self


def _format_settings_validation_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for err in exc.errors():
        if err.get("type") == "value_error":
            error = err.get("ctx", {}).get("error")
            if isinstance(error, ValueError):
                parts.append(str(error))
                continue
        loc = ".".join(str(x) for x in err.get("loc", ()))
        if loc:
            parts.append(f"{loc}: invalid configuration value")
        else:
            parts.append("invalid configuration value")
    return "; ".join(parts) if parts else "Invalid application configuration."


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        raise RuntimeError(_format_settings_validation_error(exc)) from None
