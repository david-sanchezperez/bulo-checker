"""Configuración por variables de entorno (.env)."""
import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv

    load_dotenv()  # carga .env del directorio actual si existe; no falla si no hay fichero
except ImportError:
    pass


def _env(key: str, default: str = "") -> str:
    return os.getenv(key, default)


def _int(key: str, default: int) -> int:
    val = os.getenv(key)
    return int(val) if val else default


@dataclass
class Config:
    # LiteLLM (http://localhost:4000) es la única puerta a los modelos en esta
    # máquina — nunca se habla directo con un proveedor desde este proyecto.
    litellm_base_url: str
    litellm_api_key: str
    decompose_model: str
    verdict_model: str

    # Búsquedas por afirmación (fuentes vendorizadas, sin API de pago)
    max_results_per_source: int
    sources_per_claim: int

    # Telegram (bot propio y nuevo de este proyecto, no reutilizar otro)
    telegram_token: str
    telegram_chat_id: str
    poll_timeout: int


def load() -> Config:
    return Config(
        litellm_base_url=_env("LITELLM_BASE_URL", "http://localhost:4000/v1"),
        litellm_api_key=_env("LITELLM_API_KEY", "sk-litellm-local"),
        decompose_model=_env("DECOMPOSE_MODEL", "local"),
        verdict_model=_env("VERDICT_MODEL", "deepseek-v4-flash"),
        max_results_per_source=_int("MAX_RESULTS_PER_SOURCE", 5),
        sources_per_claim=_int("SOURCES_PER_CLAIM", 4),
        telegram_token=_env("TELEGRAM_BOT_TOKEN"),
        telegram_chat_id=_env("TELEGRAM_CHAT_ID"),
        poll_timeout=_int("POLL_TIMEOUT", 25),
    )
