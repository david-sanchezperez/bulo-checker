"""Tests del pipeline de orquestación: mockean red (búsquedas) y LLM, para
comprobar la lógica de encadenado afirmación -> fuentes -> veredicto sin
depender de servicios externos."""
from unittest.mock import patch

from bulo_checker import pipeline
from bulo_checker.config import Config
from bulo_checker.sources import SearchResult


def _cfg() -> Config:
    return Config(
        litellm_base_url="http://localhost:4000/v1",
        litellm_api_key="test",
        decompose_model="local",
        verdict_model="agent",
        max_results_per_source=5,
        sources_per_claim=4,
        telegram_token="",
        telegram_chat_id="",
        poll_timeout=25,
    )


def test_resolve_input_texto_plano_no_llama_a_fetch():
    with patch.object(pipeline, "fetch_url_text") as mock_fetch:
        url_or_text, resolved = pipeline._resolve_input("El cielo es azul.")
    mock_fetch.assert_not_called()
    assert resolved == "El cielo es azul."
    assert url_or_text == "El cielo es azul."


def test_resolve_input_url_usa_fetch_url_text():
    with patch.object(pipeline, "fetch_url_text", return_value="texto extraído de la página") as mock_fetch:
        url_or_text, resolved = pipeline._resolve_input("https://example.com/noticia")
    mock_fetch.assert_called_once_with("https://example.com/noticia")
    assert resolved == "texto extraído de la página"


def test_check_sin_texto_no_llama_al_llm():
    cfg = _cfg()
    with patch.object(pipeline, "fetch_url_text", return_value=""), patch.object(
        pipeline, "decompose_claims"
    ) as mock_decompose:
        report = pipeline.check("https://example.com/vacia", cfg)
    mock_decompose.assert_not_called()
    assert report.claims == []
    assert report.resolved_text == ""


def test_check_encadena_afirmacion_fuentes_y_veredicto():
    cfg = _cfg()
    fake_results = [SearchResult("duckduckgo", "Título", "https://example.com/x", "snippet")]

    with patch.object(pipeline, "decompose_claims", return_value=["afirmación A", "afirmación B"]), patch.object(
        pipeline, "search_all", return_value=fake_results
    ) as mock_search, patch.object(
        pipeline,
        "synthesize_verdict",
        return_value={"veredicto": "confirmado", "razonamiento": "porque sí", "fuentes_citadas": ["https://example.com/x"]},
    ) as mock_synth:
        report = pipeline.check("Texto con dos afirmaciones.", cfg)

    assert len(report.claims) == 2
    assert mock_search.call_count == 2
    assert mock_synth.call_count == 2
    for cr in report.claims:
        assert cr.veredicto == "confirmado"
        assert cr.sources == fake_results
        assert cr.fuentes_citadas == ["https://example.com/x"]


def test_render_text_sin_claims():
    report = pipeline.CheckReport(input_text="x", resolved_text="x", claims=[])
    out = pipeline.render_text(report)
    assert "No se encontraron afirmaciones" in out


def test_render_text_muestra_cadena_completa():
    cr = pipeline.ClaimReport(
        claim="La afirmación X es cierta",
        sources=[SearchResult("hackernews", "Un hilo", "https://news.ycombinator.com/item?id=1", "100 puntos")],
        veredicto="contradicho",
        razonamiento="Hacker News dice lo contrario",
        fuentes_citadas=["https://news.ycombinator.com/item?id=1"],
    )
    report = pipeline.CheckReport(input_text="x", resolved_text="x", claims=[cr])
    out = pipeline.render_text(report)
    assert "La afirmación X es cierta" in out
    assert "CONTRADICHO" in out
    assert "hackernews" in out
    assert "Hacker News dice lo contrario" in out
