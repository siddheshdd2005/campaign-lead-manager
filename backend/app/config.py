from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
WHATSAPP_WEBHOOK_PATH = "/webhooks/monyfriend"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    database_url: str = "sqlite:///./data/monyfriend.db"
    redis_url: str = "redis://localhost:6379/0"
    app_env: str = "development"
    public_base_url: str = ""
    allowed_hosts: list[str] = [
        "localhost",
        "127.0.0.1",
        "testserver",
        "*.ngrok-free.app",
        "*.ngrok.app",
        "*.ngrok-free.dev",
    ]
    worker_heartbeat_path: str = ""
    admin_email: str = "admin@monyfriend.local"
    admin_password: str = ""
    encryption_key: str = ""
    webhook_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = "1408246029029139"
    whatsapp_waba_id: str = "28537487632555762"
    graph_api_version: str = "v25.0"
    whatsapp_send_enabled: bool = False
    send_interval_seconds: float = 1
    campaign_frequency_days: int = 1
    session_hours: int = 12
    max_import_rows: int = 10000
    max_upload_bytes: int = 10485760
    general_insurance_subtypes_confirmed: bool = False


settings = Settings()
(ROOT / "data").mkdir(exist_ok=True)
