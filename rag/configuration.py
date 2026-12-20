
import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def get_rag_mode():
    """
    Return the configured RAG mode.

    Supported modes:
    - offline
    - sarvam
    """

    mode = os.getenv("RAG_MODE", "offline").strip().lower()

    if mode not in ("offline", "sarvam"):
        raise RuntimeError(
            "RAG_MODE must be either offline or sarvam."
        )

    if mode == "sarvam":
        if not os.getenv("SARVAM_API_KEY", "").strip():
            raise RuntimeError(
                "Sarvam API key is missing. "
                "Cannot enable Sarvam mode."
            )

    return mode
