"""Policy document parsing and header-aware chunking (~800 chars, 100 overlap) (§3.7)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

import yaml
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

CHUNK_SIZE = 800
OVERLAP = 100
REQUIRED = (
    "slug",
    "title",
    "publisher",
    "doc_type",
    "content_kind",
    "source_url",
    "version_label",
    "fetched_at",
)


@dataclass
class Doc:
    meta: dict[str, Any]
    body: str
    content_hash: str = ""


@dataclass
class Chunk:
    index: int
    heading_path: str
    content: str
    meta: dict[str, Any] = field(default_factory=dict)


def parse(text: str) -> Doc:
    if not text.startswith("---"):
        raise ValueError("policy file needs YAML front-matter")
    _, fm, body = text.split("---", 2)
    meta = yaml.safe_load(fm) or {}
    missing = [k for k in REQUIRED if not meta.get(k)]
    if missing:
        raise ValueError(f"front-matter missing: {', '.join(missing)}")
    if meta["content_kind"] not in ("summary", "verbatim_public"):
        raise ValueError("content_kind must be summary or verbatim_public")
    body = body.strip()
    return Doc(meta, body, hashlib.sha256(body.encode()).hexdigest())


def chunk(doc: Doc) -> list[Chunk]:
    headers = [("#", "h1"), ("##", "h2"), ("###", "h3")]
    sections = MarkdownHeaderTextSplitter(headers_to_split_on=headers, strip_headers=False).split_text(
        doc.body
    )
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=OVERLAP)
    out: list[Chunk] = []
    for s in sections:
        path = " > ".join(s.metadata[h] for _, h in headers if h in s.metadata) or doc.meta["title"]
        for piece in splitter.split_text(s.page_content):
            if piece.strip():
                out.append(Chunk(len(out), path, piece.strip()))
    return out
