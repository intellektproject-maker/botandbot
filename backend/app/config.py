"""Environment configuration. Secrets live only here (never in the DB, API responses or the frontend)."""
from functools import lru_cache
from typing import Any

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore", env_ignore_empty=True)

    environment: str = "development"  # development | test | production
    database_url: str = "postgresql+psycopg://shop:shop@localhost:5432/shop"
    redis_url: str | None = None
    secret_key: str = "dev-only-insecure-key-change-me"
    data_key: str = ""  # encrypts phone numbers, addresses and private files. Losing it loses that data. See app/security/vault.py
    site_url: str = "http://localhost:3000"
    allowed_origins: str = ""  # comma separated extras; site_url is always allowed
    trusted_proxy_count: int = 1

    session_days: int = 14
    staff_session_hours: int = 12
    staff_idle_minutes: int = 120
    staff_two_step: bool = True  # staff must use an authenticator app. Cannot be turned off in production
    check_leaked_passwords: bool = True  # asks haveibeenpwned.com with 5 characters of a hash, never the password

    turnstile_site_key: str | None = None  # Cloudflare Turnstile, the check that a visitor is a person. Off without keys
    turnstile_secret_key: str | None = None
    whatsapp_code_template: str | None = None  # an approved "authentication" template. Turns on phone verification

    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    razorpay_webhook_secret: str | None = None
    razorpay_base_url: str | None = None  # test doubles only; refused in production

    shiprocket_email: str | None = None
    shiprocket_password: str | None = None
    shiprocket_webhook_token: str | None = None
    shiprocket_base_url: str = "https://apiv2.shiprocket.in/v1/external"

    ai_provider: str = ""  # gemini | groq | "" (disabled)
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_tls: bool = True
    resend_api_key: str | None = None  # email over HTTPS, for hosts that block SMTP (Railway does below its Pro plan)
    mail_from: str = "no-reply@example.invalid"

    whatsapp_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_api_version: str = "v23.0"

    google_client_id: str | None = None
    google_client_secret: str | None = None

    storage_backend: str = "local"  # local | s3
    media_dir: str = "media"
    s3_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_private_bucket: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_region: str = "auto"
    s3_public_url: str | None = None

    uploads_backup_bucket: str | None = None  # a private bucket for copies of uploaded files, when storage_backend is local
    uploads_backup_endpoint: str | None = None
    uploads_backup_key_id: str | None = None
    uploads_backup_secret: str | None = None
    uploads_backup_region: str = "auto"
    uploads_backup_style: str = "virtual"  # virtual | path

    max_request_mb: int = 12

    @property
    def is_prod(self) -> bool:
        return self.environment == "production"

    @property
    def origins(self) -> set[str]:
        return {self.site_url.rstrip("/")} | {o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()}

    @property
    def email_ready(self) -> bool:
        return bool(self.resend_api_key or self.smtp_host)

    @property
    def phone_codes(self) -> bool:
        return bool(self.whatsapp_token and self.whatsapp_phone_number_id and self.whatsapp_code_template)

    @property
    def razorpay_mode(self) -> str:
        """live / test comes from the key prefix; simulator means a test double, never a real gateway."""
        if not (self.razorpay_key_id and self.razorpay_key_secret):
            return "disabled"
        if self.razorpay_base_url:
            return "simulator"
        if not self.razorpay_key_id.startswith(("rzp_test_", "rzp_live_")):
            return "wrong"  # something else was pasted, so shoppers are not offered a payment that cannot start
        return "live" if self.razorpay_key_id.startswith("rzp_live_") else "test"

    @field_validator("razorpay_key_id", "razorpay_key_secret", "razorpay_webhook_secret", "resend_api_key", "turnstile_site_key", "turnstile_secret_key", mode="before")
    @classmethod
    def _pasted(cls, value: Any) -> Any:
        """These are pasted by hand, often with a space or a line break at the end."""
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _prod_guards(self):
        if self.is_prod:
            if len(self.secret_key) < 32 or self.secret_key.startswith("dev-only"):
                raise ValueError("SECRET_KEY must be a random string of at least 32 characters in production")
            if len(self.data_key.split(",")[0].strip()) < 32 or self.data_key == self.secret_key:
                raise ValueError("DATA_KEY must be its own random string of at least 32 characters in production")
            if not self.staff_two_step:
                raise ValueError("STAFF_TWO_STEP cannot be turned off in production")
            if not self.site_url.startswith("https://"):
                raise ValueError("SITE_URL must be https:// in production")
            if self.razorpay_base_url:
                raise ValueError("RAZORPAY_BASE_URL is for test doubles only and is refused in production")
            if self.razorpay_key_id and not self.razorpay_webhook_secret:
                raise ValueError("RAZORPAY_WEBHOOK_SECRET is required when Razorpay is enabled in production")
        return self


@lru_cache
def get_config() -> Config:
    return Config()


config = get_config()
