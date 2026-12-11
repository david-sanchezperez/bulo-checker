"""Wrapper mínimo de Telegram para bulo-checker: polling (sin webhook, ver
bulo_checker/telegram.py). Recibe texto o un enlace, ejecuta el pipeline
completo y responde con el veredicto desglosado por afirmación.

python3 -m bulo_checker.bot
"""
from __future__ import annotations

import logging
import time

from . import config as config_module
from .pipeline import check, render_text
from .telegram import Telegram

log = logging.getLogger(__name__)


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = config_module.load()
    if not cfg.telegram_token or not cfg.telegram_chat_id:
        raise RuntimeError("Faltan TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID (ver .env.example)")

    tg = Telegram(cfg.telegram_token, cfg.telegram_chat_id)
    log.info("bulo-checker escuchando por Telegram (polling)...")
    tg.send("bulo-checker listo. Manda un texto o un enlace para verificarlo.")

    while True:
        for msg in tg.poll_messages(wait=cfg.poll_timeout):
            text = (msg.get("text") or "").strip()
            if not text:
                continue
            if text.startswith("/"):
                tg.send("Manda el texto de la noticia o un enlace a ella, y te respondo con el desglose.")
                continue
            log.info("Mensaje recibido (%d caracteres), analizando...", len(text))
            tg.send("Analizando, puede tardar un minuto (descompone, busca y sintetiza cada afirmación)...")
            try:
                report = check(text, cfg)
                tg.send(render_text(report))
            except Exception as e:
                log.exception("Fallo procesando el mensaje")
                tg.send(f"No se pudo completar la verificación: {e}")
        time.sleep(1)


if __name__ == "__main__":
    run()
