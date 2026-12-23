import json

import pytest

testing = pytest.importorskip("streamlit.testing.v1")

from app import live
from src.classify import llm
from src.classify.llm import MODELS, LLMResponse, RetryableError
from src.config import ROOT

LABEL = {"id": 1, "sentiment": "negativo", "topics": ["defectuoso"], "severity": 3,
         "summary_es": "Llegó roto."}
SPEC = MODELS["flash-lite"]


class FakeClient:
    """Responde en orden lo que se le da; una excepción se lanza."""

    def __init__(self, *answers):
        self.answers, self.prompts, self.options = list(answers), [], {}

    def generate(self, system, prompt, schema):
        self.prompts.append(prompt)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return LLMResponse(json.dumps({"reviews": [answer]}), 1_000_000, 0)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(live, "RETRY_WAIT", 0)


@pytest.fixture
def demo(monkeypatch):
    """Abre la página con un Gemini simulado: los tests no gastan cuota."""
    def open_page(*answers, key="clave-falsa"):
        client = FakeClient(*answers or [LABEL])
        monkeypatch.setenv("GEMINI_API_KEY", key)
        monkeypatch.setattr(llm, "GeminiClient", lambda *args, **kwargs: client.options.update(kwargs) or client)
        live.shared_limit.clear()
        app = testing.AppTest.from_file(str(ROOT / "app" / "dashboard.py"), default_timeout=60).run()
        return app.switch_page("views/demo.py").run(), client

    yield open_page
    live.shared_limit.clear()


def submit(app):
    return next(b for b in app.button if b.label == "Clasificar").click().run()


def test_limit_counts_each_window():
    now = [0.0]
    limit = live.UsageLimit({60: 2, 3600: 3}, clock=lambda: now[0])
    limit.take()
    limit.take()
    with pytest.raises(live.LimitReached, match="minuto"):
        limit.take()
    now[0] = 61
    limit.take()
    with pytest.raises(live.LimitReached, match="día"):
        limit.take()
    now[0] = 3601
    limit.take()


def test_classify_one_masks_truncates_and_retries():
    client, limit = FakeClient(RetryableError("503"), LABEL), live.UsageLimit({60: 5})
    text = "quebrado, ana@correo.com " + "x" * 1000
    result = live.classify_one(text, client, SPEC, limit)
    assert result.label.topics == ["defectuoso"] and result.usd == pytest.approx(SPEC.price_in)
    assert "ana@" not in client.prompts[0] and len(result.text) <= live.MAX_CHARS
    assert len(limit.calls) == 2  # el reintento también gasta cupo


def test_invalid_answers_are_not_shown():
    client = FakeClient({**LABEL, "sentiment": "furioso"})
    with pytest.raises(RetryableError):
        live.classify_one("a", client, SPEC, live.UsageLimit({60: 5}))


def test_demo_shows_the_classification(demo):
    app, client = demo()
    app.button[0].click().run()  # un ejemplo llena el cuadro sin llamar a Gemini
    assert app.text_area[0].value and not client.prompts
    submit(app)
    assert not app.exception and len(client.prompts) == 1
    assert client.options["max_output_tokens"] == live.MAX_OUTPUT_TOKENS
    assert "Llegó roto." in [t.value for t in app.text]


def test_demo_ignores_empty_text(demo):
    app, client = demo()
    app.text_area[0].set_value("   ")
    submit(app)
    assert app.warning and not client.prompts


@pytest.mark.parametrize("error, kind", [
    (RetryableError("503"), "warning"), (ValueError("detalle interno"), "error")])
def test_demo_hides_error_details(demo, error, kind):
    app, _ = demo(error)
    app.text_area[0].set_value("quebrado")
    submit(app)
    message = getattr(app, kind)[0].value
    assert not app.exception and "503" not in message and "detalle" not in message


def test_demo_stops_at_shared_limit(demo):
    app, client = demo()
    app.text_area[0].set_value("quebrado")
    for _ in range(live.SHARED_LIMITS[60] + 1):
        submit(app)
    assert len(client.prompts) == live.SHARED_LIMITS[60]
    assert "límite" in app.warning[0].value


def test_demo_stops_at_visit_limit(demo):
    app, _ = demo()
    app.session_state["demo_used"] = live.PER_VISIT
    app.run()
    assert next(b for b in app.button if b.label == "Clasificar").disabled and app.info


def test_demo_without_key(demo):
    app, _ = demo(key="")
    assert not app.exception and app.info and not app.text_area
