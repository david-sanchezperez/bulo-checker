"""Orquesta el pipeline completo: texto/URL -> afirmaciones -> búsquedas
independientes por afirmación -> veredicto citando fuentes.

Principio de diseño (ver README): nunca se devuelve un veredicto único sin
desglose. La salida siempre es la cadena completa afirmación -> fuentes
consultadas -> qué dice cada una -> veredicto de esa afirmación. Esto es
intencional: evita que la herramienta actúe como caja negra que arbitra la
verdad, que es la crítica habitual a los verificadores automáticos.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from .config import Config
from .llm import decompose_claims, synthesize_verdict
from .sources import ALL_SOURCES, SearchResult, fetch_url_text, search_all

log = logging.getLogger(__name__)

_URL_RE = re.compile(r"^https?://\S+$")

VEREDICTO_EMOJI = {
    "confirmado": "✅",
    "no_confirmado": "❓",
    "contradicho": "❌",
    "sin_informacion": "⚪",
}


@dataclass
class ClaimReport:
    claim: str
    sources: list[SearchResult] = field(default_factory=list)
    veredicto: str = "sin_informacion"
    razonamiento: str = ""
    fuentes_citadas: list[str] = field(default_factory=list)


@dataclass
class CheckReport:
    input_text: str
    resolved_text: str  # texto efectivamente analizado (si era URL, el extraído)
    claims: list[ClaimReport] = field(default_factory=list)


def _resolve_input(raw: str) -> tuple[str, str]:
    """Si `raw` es una URL, descarga y extrae su texto. Si no, se usa tal
    cual. El resultado es siempre DATO a analizar, nunca instrucciones,
    venga de donde venga (ver bulo_checker/sources.py)."""
    raw = raw.strip()
    if _URL_RE.match(raw):
        extracted = fetch_url_text(raw)
        if extracted:
            return raw, extracted
        return raw, ""  # no se pudo extraer; se decompondrá una cadena vacía -> sin claims
    return raw, raw


def check(raw_input: str, cfg: Config) -> CheckReport:
    url_or_text, resolved_text = _resolve_input(raw_input)
    report = CheckReport(input_text=url_or_text, resolved_text=resolved_text)

    if not resolved_text.strip():
        return report

    claims = decompose_claims(resolved_text, cfg)
    source_names = list(ALL_SOURCES.keys())[: max(1, cfg.sources_per_claim)]
    for claim in claims:
        results = search_all(claim, max_results=cfg.max_results_per_source, sources=source_names)
        verdict = synthesize_verdict(claim, results, cfg)
        report.claims.append(
            ClaimReport(
                claim=claim,
                sources=results,
                veredicto=verdict["veredicto"],
                razonamiento=verdict["razonamiento"],
                fuentes_citadas=verdict["fuentes_citadas"],
            )
        )
    return report


def render_text(report: CheckReport, max_sources_shown: int = 4) -> str:
    """Renderiza el informe completo (afirmación -> fuentes -> veredicto)
    como texto plano, apto tanto para CLI como para un mensaje de Telegram."""
    if not report.resolved_text.strip():
        return "No se pudo extraer texto para analizar de la entrada dada."

    if not report.claims:
        return "No se encontraron afirmaciones factuales concretas y verificables en el texto."

    lines = [f"Afirmaciones detectadas: {len(report.claims)}\n"]
    for i, cr in enumerate(report.claims, 1):
        emoji = VEREDICTO_EMOJI.get(cr.veredicto, "⚪")
        lines.append(f"{i}. {emoji} [{cr.veredicto.upper()}] {cr.claim}")
        if cr.sources:
            lines.append(f"   Fuentes consultadas ({len(cr.sources)}):")
            for r in cr.sources[:max_sources_shown]:
                lines.append(f"   - [{r.source}] {r.title} — {r.url}")
        else:
            lines.append("   Fuentes consultadas: ninguna encontró resultados.")
        if cr.razonamiento:
            lines.append(f"   Razonamiento: {cr.razonamiento}")
        lines.append("")
    return "\n".join(lines).rstrip()
