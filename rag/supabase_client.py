
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


@lru_cache(maxsize=1)
def get_supabase_client():
    """
    Create one reusable Supabase client.
    Credentials are read from server-side environment variables.
    """

    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    supabase_secret = os.getenv(
        "SUPABASE_SECRET_KEY", ""
    ).strip()

    if not supabase_url:
        raise RuntimeError("SUPABASE_URL is missing.")

    if not supabase_secret:
        raise RuntimeError(
            "SUPABASE_SECRET_KEY is missing."
        )

    if not supabase_url.startswith("https://"):
        raise RuntimeError(
            "SUPABASE_URL must use HTTPS."
        )

    return create_client(
        supabase_url,
        supabase_secret,
    )


def get_storage_bucket_name():
    """Return the configured private document bucket name."""

    bucket = os.getenv(
        "SUPABASE_BUCKET",
        "campusdocs-documents",
    ).strip()

    if not bucket:
        raise RuntimeError(
            "SUPABASE_BUCKET is missing."
        )

    return bucket
