import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND.parent / ".env")

DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{(BACKEND / 'forestguard.sqlite3').as_posix()}"
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
AUTH_SECRET = os.getenv("AUTH_SECRET") or secrets.token_urlsafe(48)
CDSE_CLIENT_ID = os.getenv("CDSE_CLIENT_ID", "").strip()
CDSE_CLIENT_SECRET = os.getenv("CDSE_CLIENT_SECRET", "").strip()
NASA_FIRMS_MAP_KEY = os.getenv("NASA_FIRMS_MAP_KEY", "").strip()

MAX_AREA_KM2 = 2500
MAX_SPAN_DEGREES = 3
FIRMS_BBOX = (73.5, 11.5, 78.7, 18.6)
