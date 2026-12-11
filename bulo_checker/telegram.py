"""Cliente mínimo de la Bot API de Telegram (sin frameworks), vendorizado
desde el mismo patrón ya probado en ~/code/inbox-organizer/app/telegram.py:
polling simple (sin webhooks) con reintento tras fallo de conexión."""
from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger(__name__)


class Telegram:
    def __init__(self, token: str, chat_id: str):
        self.enabled = bool(token and chat_id)
        self.base = f"https://api.telegram.org/bot{token}"
        self.chat_id = str(chat_id)
        self.offset = 0

    def send(self, text: str) -> None:
        if not self.enabled:
            return
        for chunk in _chunks(text, 3900):
            # Sin parse_mode: el texto incluye URLs y corchetes de las
            # fuentes citadas que podrían romper el parser HTML/Markdown de
            # Telegram si no se escapan bien. Texto plano es más simple y
            # no pierde nada aquí (ver feedback_codigo_limpio del usuario).
            for attempt in range(2):
                try:
                    r = requests.post(
                        f"{self.base}/sendMessage",
                        timeout=20,
                        json={
                            "chat_id": self.chat_id,
                            "text": chunk,
                            "disable_web_page_preview": True,
                        },
                    )
                    if r.ok:
                        break
                    log.error("Telegram sendMessage %s (intento %d): %s", r.status_code, attempt + 1, r.text[:200])
                except requests.RequestException as e:
                    log.error("Telegram no disponible (intento %d): %s", attempt + 1, e)
                if attempt == 0:
                    time.sleep(3)

    def poll_messages(self, wait: int = 0) -> list[dict]:
        """Devuelve los mensajes (objeto completo de la API) SOLO del chat autorizado."""
        if not self.enabled:
            return []
        try:
            r = requests.get(
                f"{self.base}/getUpdates",
                timeout=wait + 15,
                params={"offset": self.offset, "timeout": wait, "allowed_updates": '["message"]'},
            )
            updates = r.json().get("result", []) if r.ok else []
        except (requests.RequestException, ValueError) as e:
            log.warning("Telegram getUpdates falló: %s", e)
            return []
        msgs = []
        for u in updates:
            self.offset = max(self.offset, u["update_id"] + 1)
            msg = u.get("message") or {}
            if str(msg.get("chat", {}).get("id")) != self.chat_id:
                log.warning("Mensaje ignorado de chat no autorizado: %s", msg.get("chat", {}).get("id"))
                continue
            msgs.append(msg)
        return msgs


def _chunks(text: str, size: int):
    while len(text) > size:
        cut = text.rfind("\n", 0, size)
        cut = cut if cut > 0 else size
        yield text[:cut]
        text = text[cut:].lstrip("\n")
    if text:
        yield text
