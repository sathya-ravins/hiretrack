"""Turn a pasted job post into structured fields, and into a vector for similarity.

Both sit behind small interfaces so the app runs with no model at all (rules and
feature hashing), with a local Ollama model, or with a hosted model later, and tests
never need a network.
"""

import hashlib
import itertools
import math
import re
from enum import StrEnum
from typing import Protocol

import httpx
from pydantic import BaseModel, Field, ValidationError

from hiretrack.models import EMBEDDING_DIMENSIONS


class Remote(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class ParsedJobPost(BaseModel):
    role_title: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=120)
    remote: Remote = Remote.UNKNOWN
    salary_min_gbp: int | None = Field(default=None, ge=0, le=1_000_000)
    salary_max_gbp: int | None = Field(default=None, ge=0, le=1_000_000)
    skills: list[str] = Field(default_factory=list, max_length=30)


class ParseError(Exception):
    """The model answered, but not with something usable."""


class JobPostParser(Protocol):
    name: str

    def parse(self, text: str) -> ParsedJobPost: ...


class Embedder(Protocol):
    def embed(self, text: str) -> list[float]: ...


# A short list on purpose: the rules parser is a fallback, not a skills taxonomy.
KNOWN_SKILLS = (
    "Python", "SQL", "Java", "Go", "Rust", "TypeScript", "JavaScript", "React", "Spark",
    "Airflow", "Dagster", "dbt", "Kafka", "AWS", "Azure", "GCP", "Terraform", "Kubernetes",
    "Docker", "PostgreSQL", "Snowflake", "BigQuery", "Tableau", "Power BI", "Excel",
    "PyTorch", "TensorFlow", "scikit-learn", "pandas", "FastAPI",
)  # fmt: skip
_SALARY = re.compile(r"£\s?(\d{2,3})(?:,(\d{3})|\s?[kK])")
_TITLE = re.compile(r"^(?:job title|role|position)\s*[:\-]\s*(.+)$", re.IGNORECASE | re.MULTILINE)
_LOCATION = re.compile(r"^(?:location|based in)\s*[:\-]\s*(.+)$", re.IGNORECASE | re.MULTILINE)


def _salary_values(text: str) -> list[int]:
    values = []
    for thousands, hundreds in _SALARY.findall(text):
        values.append(int(thousands) * 1000 + (int(hundreds) if hundreds else 0))
    return values


def _remote(text: str) -> Remote:
    lowered = text.lower()
    if "hybrid" in lowered:
        return Remote.HYBRID
    if re.search(r"\b(fully remote|remote-first|100% remote|work from anywhere)\b", lowered):
        return Remote.REMOTE
    if re.search(r"\b(on-?site|in the office five days)\b", lowered):
        return Remote.ONSITE
    return Remote.UNKNOWN


class RulesParser:
    """Regular expressions for the parts of a UK job post that follow conventions."""

    name = "rules"

    def parse(self, text: str) -> ParsedJobPost:
        title = _TITLE.search(text)
        location = _LOCATION.search(text)
        salaries = _salary_values(text)
        skills = [
            skill
            for skill in KNOWN_SKILLS
            if re.search(rf"(?<![\w+#]){re.escape(skill)}(?![\w+#])", text, re.IGNORECASE)
        ]
        return ParsedJobPost(
            role_title=title.group(1).strip()[:200] if title else None,
            location=location.group(1).strip()[:120] if location else None,
            remote=_remote(text),
            salary_min_gbp=min(salaries) if salaries else None,
            salary_max_gbp=max(salaries) if salaries else None,
            skills=skills,
        )


_PROMPT = """Extract fields from this UK job post. Use null when the post does not say.
Salaries are annual, in whole pounds. List at most 15 skills as short names.

Job post:
---
{text}
---"""


class OllamaParser:
    """A local model through Ollama's chat API, constrained to the JSON schema."""

    name = "ollama"

    def __init__(self, client: httpx.Client, model: str) -> None:
        self._client = client
        self._model = model

    def parse(self, text: str) -> ParsedJobPost:
        response = self._client.post(
            "/api/chat",
            json={
                "model": self._model,
                "messages": [{"role": "user", "content": _PROMPT.format(text=text[:12_000])}],
                "format": ParsedJobPost.model_json_schema(),
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=120,
        )
        response.raise_for_status()
        try:
            return ParsedJobPost.model_validate_json(response.json()["message"]["content"])
        except (KeyError, ValidationError) as error:
            raise ParseError(f"model output did not match the schema: {error}") from error


_WORD = re.compile(r"[a-z0-9+#]+")


class HashingEmbedder:
    """Feature hashing of words and word pairs into a fixed-size unit vector.

    Not semantic: "data engineer" and "ETL developer" share nothing. It gives local
    runs and tests a deterministic vector of the right size, and posts that share
    vocabulary still land close together.
    """

    def embed(self, text: str) -> list[float]:
        words = _WORD.findall(text.lower())
        features = words + [f"{a} {b}" for a, b in itertools.pairwise(words)]
        vector = [0.0] * EMBEDDING_DIMENSIONS
        for feature in features:
            digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % EMBEDDING_DIMENSIONS
            vector[index] += 1.0 if digest[4] & 1 else -1.0
        norm = math.sqrt(sum(v * v for v in vector))
        return [v / norm for v in vector] if norm else vector


class OllamaEmbedder:
    def __init__(self, client: httpx.Client, model: str) -> None:
        self._client = client
        self._model = model

    def embed(self, text: str) -> list[float]:
        response = self._client.post(
            "/api/embed", json={"model": self._model, "input": text[:12_000]}, timeout=60
        )
        response.raise_for_status()
        vector: list[float] = response.json()["embeddings"][0]
        if len(vector) != EMBEDDING_DIMENSIONS:
            raise ParseError(f"{self._model} returns {len(vector)} dimensions, not 768")
        return vector
