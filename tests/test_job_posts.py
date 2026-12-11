import json
import math

import httpx
import pytest

from hiretrack.job_posts import (
    HashingEmbedder,
    OllamaEmbedder,
    OllamaParser,
    ParsedJobPost,
    ParseError,
    Remote,
    RulesParser,
)
from hiretrack.models import EMBEDDING_DIMENSIONS

POST = """Job title: Senior Data Engineer
Location: Manchester
Salary: £55,000 - £70k plus pension
Hybrid, two days a week in the office.

You will build pipelines in Python and SQL on AWS, orchestrated with Dagster.
Experience with dbt and Terraform is a plus. Not a Java role.
"""


def test_rules_parser_reads_conventional_fields() -> None:
    parsed = RulesParser().parse(POST)
    assert parsed.role_title == "Senior Data Engineer"
    assert parsed.location == "Manchester"
    assert parsed.remote is Remote.HYBRID
    assert (parsed.salary_min_gbp, parsed.salary_max_gbp) == (55_000, 70_000)
    assert parsed.skills == ["Python", "SQL", "Java", "Dagster", "dbt", "AWS", "Terraform"]


def test_rules_parser_does_not_find_go_inside_words() -> None:
    assert "Go" not in RulesParser().parse("Good communication and a can-do attitude.").skills


def _ollama(handler: httpx.MockTransport) -> httpx.Client:
    return httpx.Client(base_url="http://ollama.test", transport=handler)


def test_ollama_parser_sends_the_schema_and_validates_the_answer() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        answer = {"role_title": "Data Engineer", "remote": "remote", "skills": ["Python"]}
        return httpx.Response(200, json={"message": {"content": json.dumps(answer)}})

    parsed = OllamaParser(_ollama(httpx.MockTransport(handler)), "qwen2.5:3b-instruct").parse(POST)

    assert parsed == ParsedJobPost(
        role_title="Data Engineer", remote=Remote.REMOTE, skills=["Python"]
    )
    assert seen["format"] == ParsedJobPost.model_json_schema()
    assert seen["options"] == {"temperature": 0}


def test_ollama_parser_rejects_output_outside_the_schema() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": '{"remote": "sometimes"}'}})

    with pytest.raises(ParseError, match="schema"):
        OllamaParser(_ollama(httpx.MockTransport(handler)), "m").parse(POST)


def test_ollama_embedder_checks_dimensions() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"embeddings": [[0.1] * 384]})

    with pytest.raises(ParseError, match="384 dimensions"):
        OllamaEmbedder(_ollama(httpx.MockTransport(handler)), "all-minilm").embed("text")


def test_ollama_embedder_returns_the_vector() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"embeddings": [[0.5] * EMBEDDING_DIMENSIONS]})

    vector = OllamaEmbedder(_ollama(httpx.MockTransport(handler)), "nomic-embed-text").embed("x")
    assert len(vector) == EMBEDDING_DIMENSIONS


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_hashing_embedder_is_unit_length_and_deterministic() -> None:
    embedder = HashingEmbedder()
    vector = embedder.embed(POST)
    assert len(vector) == EMBEDDING_DIMENSIONS
    assert math.isclose(math.sqrt(sum(v * v for v in vector)), 1.0)
    assert embedder.embed(POST) == vector
    assert embedder.embed("") == [0.0] * EMBEDDING_DIMENSIONS


def test_hashing_embedder_puts_shared_vocabulary_closer() -> None:
    embedder = HashingEmbedder()
    data = embedder.embed("data engineer building python pipelines on aws")
    similar = embedder.embed("senior data engineer, python pipelines, aws")
    unrelated = embedder.embed("registered nurse for a busy surgical ward")
    assert _cosine(data, similar) > _cosine(data, unrelated)
