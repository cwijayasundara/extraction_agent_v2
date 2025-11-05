import os
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from dotenv import load_dotenv

load_dotenv()

_STUB_ENV_FLAG = "LLAMA_PARSE_USE_STUB"


def _should_use_stub() -> bool:
    """Return True when the stubbed parser should be used."""
    value = os.getenv(_STUB_ENV_FLAG, "")
    if value:
        return value.lower() in {"1", "true", "yes", "stub"}
    return False


def _build_stub_client() -> SimpleNamespace:
    """Return a lightweight stub compatible with the LlamaParse interface."""

    def _load_data(file_path: str):
        file_name = Path(file_path).name
        stub_text = f"[Stub parse output for {file_name}]"
        return [SimpleNamespace(text=stub_text)]

    return SimpleNamespace(load_data=_load_data)


@lru_cache(maxsize=1)
def get_parse_client(**kwargs):
    """
    Return a configured LlamaParse client (cached for reuse).

    Uses a stub client when LLAMA_PARSE_USE_STUB is truthy to speed up local tests.
    """
    if _should_use_stub():
        return _build_stub_client()

    from llama_cloud_services.parse import LlamaParse  # Lazy import for faster startup

    api_key = os.getenv("LLAMA_CLOUD_API_KEY")
    if not api_key:
        raise ValueError("LLAMA_CLOUD_API_KEY is not set in the environment.")

    return LlamaParse(
        api_key=api_key,
        parse_mode="parse_page_with_agent",
        model="gemini-2.5-flash",
        high_res_ocr=True,
        adaptive_long_table=True,
        outlined_table_extraction=True,
        output_tables_as_HTML=False,
        take_screenshot=False,
        **kwargs,
    )
