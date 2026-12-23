"""Pruebas del clasificador con un LLM simulado. No usan la API ni gastan cuota."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pandas as pd
import pytest

from src.classify import llm_classifier as lc
from src.classify.llm import MODELS, GeminiClient, LLMResponse, RetryableError
from src.classify.prompts import SYSTEM_PROMPT, BatchResponse, build_prompt, parse_response
from src.classify.taxonomy import SENTIMENT_RULES, TAXONOMY, TOPIC_RULES
from src.evaluate import compare as compare_module
from src.evaluate.compare import compare, topic_report
from src.evaluate.metrics import SENTIMENTS


def label(i, **changes):
    base = {"id": i, "sentiment": "negativo", "topics": ["demora"], "severity": 2, "summary_es": "x"}
    return base | changes


class FakeClient:
    """Responde a todo, salvo los textos en `skip`, que omite las primeras veces."""

    def __init__(self, skip=(), fail_first=0):
        self.skip = dict.fromkeys(skip, 1)
        self.fail_first = fail_first
        self.batches = []

    def generate(self, system, prompt, schema):
        if self.fail_first:
            self.fail_first -= 1
            raise RetryableError("429")
        items = json.loads(prompt)["reviews"]
        self.batches.append([r["text"] for r in items])
        answers = []
        for r in items:
            if self.skip.get(r["text"]):
                self.skip[r["text"]] -= 1
            else:
                answers.append(label(r["id"], summary_es=r["text"]))
        return LLMResponse(json.dumps({"reviews": answers}), 100, 50)


@pytest.fixture
def reviews():
    return pd.DataFrame({"review_id": [f"r{i}" for i in range(5)], "text": [f"t{i}" for i in range(5)]})


def run(reviews, client, path, **kwargs):
    return lc.classify(reviews, client, path, sleep=lambda s: None, **{"batch_size": 2} | kwargs)


def test_prompt_includes_every_topic():
    assert all(f"- {key}: " in SYSTEM_PROMPT for key in TAXONOMY)


def test_parse_response_keeps_only_valid_items():
    raw = json.dumps({"reviews": [
        label(1),
        label(2, sentiment="enojado"),
        label(3, topics=["inventado"]),
        label(4, severity=9),
        label(99),
        label(5), label(5),
    ]})
    assert list(parse_response(raw, 6)) == [1]


@pytest.mark.parametrize("raw", ["", "no es json", "[]", '{"otra": 1}', '{"reviews": null}'])
def test_parse_response_tolerates_garbage(raw):
    assert parse_response(raw, 3) == {}


def test_classify_matches_each_answer_to_its_review(reviews, tmp_path):
    client = FakeClient()
    out = run(reviews, client, tmp_path / "r.jsonl")
    assert client.batches == [["t0", "t1"], ["t2", "t3"], ["t4"]]
    assert dict(zip(out["review_id"], out["summary_es"], strict=True)) == {
        f"r{i}": f"t{i}" for i in range(5)
    }


def test_classify_resumes_without_repeating(reviews, tmp_path):
    path = tmp_path / "r.jsonl"
    run(reviews.head(2), FakeClient(), path)
    client = FakeClient()
    out = run(reviews, client, path)
    assert client.batches == [["t2", "t3"], ["t4"]]
    assert len(out) == 5


def test_classify_retries_omitted_reviews(reviews, tmp_path):
    client = FakeClient(skip=["t1"])
    out = run(reviews, client, tmp_path / "r.jsonl")
    assert client.batches[-1] == ["t1"]
    assert sorted(out["review_id"]) == list(reviews["review_id"])


def test_interrupted_line_is_requested_again(reviews, tmp_path):
    path = tmp_path / "r.jsonl"
    run(reviews.head(2), FakeClient(), path)
    path.write_text(path.read_text(encoding="utf-8")[:-10], encoding="utf-8", newline="\n")
    out = run(reviews, FakeClient(), path)
    assert sorted(out["review_id"]) == list(reviews["review_id"])


def test_line_cut_in_the_middle_of_an_accent_does_not_block_the_rest(tmp_path):
    path = tmp_path / "r.jsonl"
    path.write_bytes('{"review_id": "a"}\n{"review_id": "b", "summary_es": "devolució'.encode()[:-1])
    assert lc.read_jsonl(path)["review_id"].tolist() == ["a"]


def test_temporary_errors_are_retried_then_raised(reviews, tmp_path):
    assert len(run(reviews, FakeClient(fail_first=2), tmp_path / "a.jsonl")) == 5
    with pytest.raises(RetryableError):
        run(reviews, FakeClient(fail_first=99), tmp_path / "b.jsonl")


def test_cost_summary():
    usage = pd.DataFrame({
        "reviews": [20, 0], "input_tokens": [1_000_000, 0], "output_tokens": [0, 1_000_000],
        "seconds": [4, 6],
    })
    cost = lc.cost_summary(usage, MODELS["flash-lite"])
    assert cost["usd_total"] == pytest.approx(0.30 + 2.50)
    assert cost["segundos_por_1000"] == pytest.approx(500)


def test_topic_report_counts_multiple_topics():
    report = topic_report([["demora", "calidad"], []], [["demora"], ["otro"]])
    assert report.loc["demora", "f1"] == 1
    assert report.loc["calidad", "recall"] == 0
    assert report.loc["global (micro)", "precision"] == 0.5


def test_compare_uses_only_common_reviews():
    ids = ["a", "b", "c"]
    gold = pd.DataFrame({
        "review_id": ids, "sentiment": ["negativo", "neutro", "positivo"],
        "topics": [["demora"], [], []], "weight": 1.0,
    })
    baseline = pd.DataFrame({"review_id": ids, "predicted": "positivo"})
    llm = pd.DataFrame({
        "review_id": ["b", "a"], "sentiment": ["neutro", "negativo"], "topics": [[], ["demora"]],
    })
    table = compare(gold, baseline, {"flash": llm})
    assert table["reseñas"].tolist() == [2, 2]
    assert table.loc["flash", "problemas_f1"] == 1
    assert table.loc["línea base", "sentimiento_f1"] == 0


@pytest.fixture
def fake_gemini():
    """Servidor local que imita a Gemini y guarda lo que recibe."""
    received, replies = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            received.append((self.path, body))
            status, answer = replies.pop(0) if len(replies) > 1 else replies[0]
            data = json.dumps(answer).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", received, replies
    server.shutdown()


def test_gemini_client_request_and_response(fake_gemini):
    pytest.importorskip("google.genai")
    url, received, replies = fake_gemini
    replies.append((200, {
        "id": "x", "object": "interaction", "status": "completed", "model": "gemini-3.5-flash-lite",
        "created": "2026-12-21T00:00:00Z", "updated": "2026-12-21T00:00:00Z",
        "steps": [{"type": "model_output", "content": [
            {"type": "text", "text": json.dumps({"reviews": [label(1)]})}]}],
        "usage": {"total_input_tokens": 10, "total_output_tokens": 5, "total_thought_tokens": 2},
    }))
    client = GeminiClient(MODELS["flash-lite"], api_key="prueba", base_url=url, max_output_tokens=50)
    response = client.generate(SYSTEM_PROMPT, build_prompt(["Chegou tarde"]), BatchResponse)

    path, body = received[0]
    assert path.endswith("/interactions")
    assert body["model"] == "gemini-3.5-flash-lite"
    assert body["store"] is False
    assert body["generation_config"]["thinking_level"] == "minimal"
    assert body["generation_config"]["max_output_tokens"] == 50
    assert body["response_format"]["mime_type"] == "application/json"
    assert (response.input_tokens, response.output_tokens) == (10, 7)
    assert parse_response(response.text, 1)[1].topics == ["demora"]


@pytest.mark.parametrize(("status", "retryable"), [(429, True), (400, False)])
def test_gemini_client_classifies_errors(fake_gemini, status, retryable):
    pytest.importorskip("google.genai")
    url, received, replies = fake_gemini
    replies.append((status, {"error": {"code": status, "message": "fallo", "status": "X"}}))
    client = GeminiClient(MODELS["flash-lite"], api_key="prueba", base_url=url)
    with pytest.raises(Exception) as caught:
        client.generate("s", "p", BatchResponse)
    assert isinstance(caught.value, RetryableError) is retryable
    assert len(received) == 1  # el SDK no reintenta por su cuenta


def test_prompt_uses_same_rules_as_manual_labeling():
    assert all(rule in SYSTEM_PROMPT for rule in [*SENTIMENT_RULES.values(), *TOPIC_RULES])
    assert set(SENTIMENT_RULES) == set(SENTIMENTS)


def test_load_gold_separates_phases_and_reweights(tmp_path, monkeypatch):
    sample = tmp_path / "sample.csv"
    pd.DataFrame({
        "review_id": ["a", "b", "c", "d"], "phase": ["calibracion"] + ["evaluacion"] * 3,
        "stratum": ["negativo"] * 2 + ["positivo"] * 2, "weight": [5.0, 5.0, 40.0, 40.0], "text": "t",
    }).to_csv(sample, index=False)
    labels = pd.DataFrame({
        "review_id": ["a", "b", "c"], "sentiment": "negativo", "topics": ["demora", "demora;otro", ""],
    })
    monkeypatch.setattr(compare_module, "GOLD_SAMPLE_PATH", sample)
    monkeypatch.setattr(compare_module, "final_labels", lambda: labels)
    gold = compare_module.load_gold().set_index("review_id")
    assert gold["weight"].to_dict() == {"b": 10, "c": 80}  # población de cada grupo
    assert gold["topics"].to_dict() == {"b": ["demora", "otro"], "c": []}
    assert list(compare_module.load_gold("calibracion")["review_id"]) == ["a"]
