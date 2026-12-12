"""Base de conocimiento oficial curada y recuperación léxica sin dependencias externas."""

import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
KNOWLEDGE_FILE = DATA_DIR / "knowledge_base.json"
MIN_SCORE = 1.0
STOPWORDS = frozenset(
    "como cual cuales cuando donde que quien para por con sin una uno unos unas los las del "
    "al el la lo le les se su sus mi mis tu tus es son esta estan este estos estas ese esa eso "
    "hay hacer hago puedo debo deben debe tengo tiene tienen mas muy pero porque sobre entre "
    "casa vivienda hogar dengue rikuy".split()
)


@dataclass(frozen=True)
class Chunk:
    id: str
    document: str
    section: str
    pages: tuple[int, ...]
    title: str
    topics: tuple[str, ...]
    text: str
    referral_only: bool


@dataclass(frozen=True)
class KnowledgeBase:
    documents: dict[str, dict[str, str]]
    chunks: tuple[Chunk, ...]

    def get(self, chunk_id: str) -> Chunk:
        return next(chunk for chunk in self.chunks if chunk.id == chunk_id)


def fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def stem(token: str) -> str:
    for suffix in ("es", "s"):
        if len(token) > 4 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def tokenize(text: str) -> list[str]:
    return [stem(token) for token in re.findall(r"[a-z0-9]+", fold(text)) if len(token) > 2 and token not in STOPWORDS]


@cache
def load_knowledge_base(path: Path = KNOWLEDGE_FILE) -> KnowledgeBase:
    raw = json.loads(path.read_text(encoding="utf-8"))
    chunks = tuple(
        Chunk(
            id=item["id"],
            document=item["document"],
            section=item["section"],
            pages=tuple(item["pages"]),
            title=item["title"],
            topics=tuple(item["topics"]),
            text=item["text"],
            referral_only=bool(item.get("referral_only", False)),
        )
        for item in raw["chunks"]
    )
    return KnowledgeBase(documents=raw["documents"], chunks=chunks)


class Retriever:
    def __init__(self, knowledge_base: KnowledgeBase) -> None:
        self.chunks = [chunk for chunk in knowledge_base.chunks if not chunk.referral_only]
        self.terms: list[Counter[str]] = []
        for chunk in self.chunks:
            terms = Counter(tokenize(f"{chunk.title} {chunk.text}"))
            for topic in chunk.topics:
                for token in tokenize(topic):
                    terms[token] += 2
            self.terms.append(terms)
        document_frequency = Counter(token for terms in self.terms for token in terms)
        total = len(self.chunks)
        self.idf = {token: math.log((total + 1) / (count + 0.5)) for token, count in document_frequency.items()}

    def search(self, query: str, limit: int = 3) -> list[Chunk]:
        query_tokens = set(tokenize(query))
        scored = []
        for chunk, terms in zip(self.chunks, self.terms, strict=True):
            score = sum(self.idf[token] * (1 + math.log(terms[token])) for token in query_tokens if token in terms)
            if score >= MIN_SCORE:
                scored.append((score, chunk))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [chunk for _, chunk in scored[:limit]]


@cache
def default_retriever() -> Retriever:
    return Retriever(load_knowledge_base())
