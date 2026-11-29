"""Runtime configuration loaded from the repository root .env."""
from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = PROJECT_DIR.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    web_origin: str
    database_url: str
    firebase_project_id: str
    google_application_credentials: str
    model_provider: str
    allow_local_dev_auth: bool

    @property
    def firebase_enabled(self) -> bool:
        return bool(self.firebase_project_id)

    @property
    def postgres_enabled(self) -> bool:
        return bool(self.database_url)


def get_settings() -> Settings:
    firebase_project_id = os.getenv("FIREBASE_PROJECT_ID", "").strip()
    allow_dev_raw = os.getenv("ALLOW_LOCAL_DEV_AUTH", "").strip().lower()
    # Local dev token auth is strictly disabled whenever Firebase is configured.
    allow_local_dev_auth = (
        False
        if firebase_project_id
        else allow_dev_raw in ("", "1", "true", "yes")
    )
    return Settings(
        web_origin=os.getenv("WEB_ORIGIN", "http://localhost:5173").strip(),
        database_url=os.getenv("DATABASE_URL", "").strip(),
        firebase_project_id=firebase_project_id,
        google_application_credentials=os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip(),
        model_provider=os.getenv("MODEL_PROVIDER", "fixture").strip(),
        allow_local_dev_auth=allow_local_dev_auth,
    )
