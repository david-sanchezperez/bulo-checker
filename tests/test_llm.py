"""Tests de la capa LLM: no tocan red real, mockean el cliente OpenAI que
habla con LiteLLM."""
import json
from types import SimpleNamespace
from unittest.mock import patch

from bulo_checker import llm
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


def _fake_response(content: str):
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    return SimpleNamespace(choices=[choice])


def test_parse_json_strips_think_tags():
    text = "<think>razonando...</think>{\"a\": 1}"
    assert llm._parse_json(text) == {"a": 1}


def test_parse_json_sin_json_lanza_error():
    try:
        llm._parse_json("no hay json aquí")
        assert False, "debería haber lanzado ValueError"
    except ValueError:
        pass


def test_decompose_claims_filtra_vacios_y_usa_el_modelo_configurado():
    payload = json.dumps({"claims": ["La Tierra tiene un satélite natural", "  ", ""]})
    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: _fake_response(payload))
        )
    )
    captured = {}

    def fake_create(**kwargs):
        captured.update(kwargs)
        return _fake_response(payload)

    fake_client.chat.completions.create = fake_create

    with patch.object(llm, "_client", return_value=fake_client):
        claims = llm.decompose_claims("texto de entrada cualquiera", _cfg())

    assert claims == ["La Tierra tiene un satélite natural"]
    assert captured["model"] == "local"


def test_synthesize_verdict_sin_fuentes_no_inventa():
    """Si no hay resultados de búsqueda, el prompt se lo dice explícitamente
    al modelo — aquí comprobamos que el bloque de fuentes refleja eso."""
    payload = json.dumps({"veredicto": "sin_informacion", "razonamiento": "sin fuentes", "fuentes_citadas": []})
    captured = {}

    def fake_create(**kwargs):
        captured.update(kwargs)
        return _fake_response(payload)

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))

    with patch.object(llm, "_client", return_value=fake_client):
        verdict = llm.synthesize_verdict("afirmación de prueba", [], _cfg())

    assert verdict["veredicto"] == "sin_informacion"
    user_msg = captured["messages"][1]["content"]
    assert "no se encontró ningún resultado" in user_msg
    assert captured["model"] == "agent"


def test_synthesize_verdict_cita_las_fuentes_recuperadas():
    payload = json.dumps(
        {
            "veredicto": "confirmado",
            "razonamiento": "DuckDuckGo lo corrobora",
            "fuentes_citadas": ["https://example.com/a"],
        }
    )
    captured = {}

    def fake_create(**kwargs):
        captured.update(kwargs)
        return _fake_response(payload)

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    results = [SearchResult("duckduckgo", "Título", "https://example.com/a", "snippet relevante")]

    with patch.object(llm, "_client", return_value=fake_client):
        verdict = llm.synthesize_verdict("afirmación de prueba", results, _cfg())

    assert verdict["veredicto"] == "confirmado"
    assert verdict["fuentes_citadas"] == ["https://example.com/a"]
    user_msg = captured["messages"][1]["content"]
    assert "https://example.com/a" in user_msg


def test_synthesize_verdict_veredicto_invalido_cae_a_sin_informacion():
    payload = json.dumps({"veredicto": "verdad_absoluta", "razonamiento": "", "fuentes_citadas": []})
    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: _fake_response(payload)))
    )
    with patch.object(llm, "_client", return_value=fake_client):
        verdict = llm.synthesize_verdict("afirmación", [], _cfg())
    assert verdict["veredicto"] == "sin_informacion"
