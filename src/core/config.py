import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


def gemini_settings():
    load_dotenv(ROOT / ".env")
    return (
        os.getenv("GEMINI_API_KEY", "").strip(),
        os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.1-flash-lite",
    )
