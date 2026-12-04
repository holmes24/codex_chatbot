"""RAG pipeline: extraction -> cleaning -> structure-aware chunking -> embeddings -> Qdrant -> hybrid retrieval.

Only approved documents in knowledge_base/documents are ingested. No citizen records are ever stored here.

Embeddings:
  * OPENAI_API_KEY set   -> text-embedding-3-small (1536 dims), collection `wb_kb_openai_1536`
  * no key (demo/dev)    -> local hashing embedder (fallback, lower quality), collection `wb_kb_localhash_768`
Retrieval: dense cosine search in Qdrant fused (RRF) with BM25 keyword scoring = hybrid retrieval.
"""
from __future__ import annotations

import hashlib
import html
import logging
import math
import re
import threading
import uuid
import zipfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.core.config import get_settings

log = logging.getLogger(__name__)
NAMESPACE = uuid.UUID("6f1c2b8e-1d1f-4a55-9b7a-3c0d7e0b1a01")
TOKEN_RE = re.compile(r"[\wঀ-৿ऀ-ॿ]+", re.UNICODE)
STOP = set("a an the is are was were be to of and or in on for with how do i my me what can you your it this that by from at as".split())


def tokenize(text: str) -> list[str]:
    return [t for t in (m.lower() for m in TOKEN_RE.findall(text)) if t not in STOP]


# ------------------------------------------------------------------ extraction
def _read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf8")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def extract(path: Path) -> tuple[dict, str]:
    """Returns (front-matter metadata, body text)."""
    if path.suffix.lower() == ".docx":
        return {"title": path.stem.replace("_", " ")}, _read_docx(path)
    text = path.read_text(encoding="utf8")
    meta: dict[str, str] = {}
    if text.startswith("---"):
        _, fm, text = text.split("---", 2)
        for line in fm.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    return meta, text


def clean(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# ------------------------------------------------------------------ chunking
@dataclass
class Chunk:
    text: str
    section: str
    index: int


def chunk_document(text: str, chunk_tokens: int, overlap_tokens: int) -> list[Chunk]:
    """Split on markdown headings first, then window long sections (~1.3 tokens per word)."""
    words_per_chunk = max(50, int(chunk_tokens / 1.3))
    overlap_words = int(overlap_tokens / 1.3)
    sections: list[tuple[str, str]] = []
    current_title, buf = "Introduction", []
    for line in text.splitlines():
        if re.match(r"^#{1,4}\s", line):
            if "".join(buf).strip():
                sections.append((current_title, "\n".join(buf).strip()))
            current_title, buf = line.lstrip("#").strip(), []
        else:
            buf.append(line)
    if "".join(buf).strip():
        sections.append((current_title, "\n".join(buf).strip()))

    chunks: list[Chunk] = []
    for title, body in sections:
        words = body.split()
        start = 0
        while start < len(words):
            piece = " ".join(words[start:start + words_per_chunk])
            chunks.append(Chunk(text=f"{title}\n{piece}", section=title, index=len(chunks)))
            if start + words_per_chunk >= len(words):
                break
            start += words_per_chunk - overlap_words
    return chunks


# ------------------------------------------------------------------ embeddings
class LocalHashEmbedder:
    """Deterministic fallback embedder (feature hashing of unigrams + bigrams). Used only without OPENAI_API_KEY."""
    name, dim = "localhash", 768

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            toks = tokenize(t)
            feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
            vec = [0.0] * self.dim
            for f in feats:
                h = int(hashlib.md5(f.encode()).hexdigest(), 16)
                vec[h % self.dim] += 1.0 if (h >> 64) & 1 else -1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


class OpenAIEmbedder:
    name = "openai"

    def __init__(self) -> None:
        from openai import OpenAI
        s = get_settings()
        self.client = OpenAI(api_key=s.openai_api_key)
        self.model, self.dim = s.openai_embedding_model, s.openai_embedding_dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self.client.embeddings.create(model=self.model, input=texts, dimensions=self.dim)
        return [d.embedding for d in resp.data]


# ------------------------------------------------------------------ store + retrieval
class KnowledgeBase:
    def __init__(self) -> None:
        s = get_settings()
        self.settings = s
        self.embedder = OpenAIEmbedder() if s.llm_enabled else LocalHashEmbedder()
        self.collection = f"wb_kb_{self.embedder.name}_{self.embedder.dim}"
        if s.qdrant_url:
            self.client = QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key or None)
            self.qdrant_mode = "server"
        else:
            Path(s.qdrant_local_path).mkdir(parents=True, exist_ok=True)
            self.client = QdrantClient(path=s.qdrant_local_path)
            self.qdrant_mode = "embedded"
        self._lock = threading.Lock()
        self._bm25_docs: list[dict] = []
        self._ensure_collection()
        self._load_bm25()

    def _ensure_collection(self) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection, vectors_config=qm.VectorParams(size=self.embedder.dim, distance=qm.Distance.COSINE))
            if self.qdrant_mode == "server":  # embedded Qdrant ignores payload indexes
                for field in ("category", "language", "document_id"):
                    self.client.create_payload_index(self.collection, field, qm.PayloadSchemaType.KEYWORD)

    def _load_bm25(self) -> None:
        docs, offset = [], None
        while True:
            points, offset = self.client.scroll(self.collection, limit=256, offset=offset, with_payload=True)
            docs.extend({"id": str(p.id), **(p.payload or {})} for p in points)
            if offset is None:
                break
        self._bm25_docs = docs
        self._df = Counter(t for d in docs for t in set(tokenize(d["text"])))
        self._avgdl = (sum(len(tokenize(d["text"])) for d in docs) / len(docs)) if docs else 1.0

    def count(self) -> int:
        return self.client.count(self.collection).count

    def ingest_directory(self, directory: str | None = None) -> dict[str, Any]:
        directory = Path(directory or self.settings.knowledge_base_dir)
        report = {"documents": 0, "chunks_added": 0, "skipped_unchanged": 0, "files": []}
        with self._lock:
            for path in sorted(directory.glob("*")):
                if path.suffix.lower() not in (".md", ".txt", ".docx"):
                    continue
                meta, body = extract(path)
                body = clean(body)
                doc_hash = hashlib.sha256(body.encode()).hexdigest()
                document_id = meta.get("document_id") or path.stem
                existing = self.client.scroll(self.collection, limit=1, with_payload=["doc_hash"], scroll_filter=qm.Filter(
                    must=[qm.FieldCondition(key="document_id", match=qm.MatchValue(value=document_id))]))[0]
                report["documents"] += 1
                if existing and (existing[0].payload or {}).get("doc_hash") == doc_hash:
                    report["skipped_unchanged"] += 1  # duplicate prevention
                    continue
                if existing:  # changed document -> replace its chunks
                    self.client.delete(self.collection, points_selector=qm.FilterSelector(filter=qm.Filter(
                        must=[qm.FieldCondition(key="document_id", match=qm.MatchValue(value=document_id))])))
                chunks = chunk_document(body, self.settings.rag_chunk_tokens, self.settings.rag_chunk_overlap)
                vectors = self.embedder.embed([c.text for c in chunks])
                points = [qm.PointStruct(
                    id=str(uuid.uuid5(NAMESPACE, f"{document_id}:{c.index}:{hashlib.md5(c.text.encode()).hexdigest()}")),
                    vector=v,
                    payload={"document_id": document_id, "source": meta.get("source", path.name), "file": path.name,
                             "title": meta.get("title", path.stem), "category": meta.get("category", "general"),
                             "language": meta.get("language", "en"), "page_number": c.index + 1,
                             "section": c.section, "text": c.text, "doc_hash": doc_hash},
                ) for c, v in zip(chunks, vectors)]
                self.client.upsert(self.collection, points=points)
                report["chunks_added"] += len(points)
                report["files"].append({"file": path.name, "chunks": len(points)})
            self._load_bm25()
        return report

    def _bm25(self, query: str, k1: float = 1.5, b: float = 0.75) -> dict[str, float]:
        q = tokenize(query)
        n = len(self._bm25_docs)
        scores: dict[str, float] = {}
        for d in self._bm25_docs:
            toks = tokenize(d["text"])
            tf = Counter(toks)
            s = 0.0
            for t in q:
                if t in tf:
                    idf = math.log(1 + (n - self._df[t] + 0.5) / (self._df[t] + 0.5))
                    s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(toks) / self._avgdl))
            if s > 0:
                scores[d["id"]] = s
        return scores

    def search(self, query: str, top_k: int | None = None, category: str | None = None, language: str | None = None) -> list[dict]:
        """Prefers documents in the citizen's language and falls back to all languages (English guides)."""
        if language and language != "en":
            hits = self._search(query, top_k, category, language)
            if hits:
                return hits
        return self._search(query, top_k, category, None)

    def _search(self, query: str, top_k: int | None, category: str | None, language: str | None) -> list[dict]:
        top_k = top_k or self.settings.rag_top_k
        must = [qm.FieldCondition(key=k, match=qm.MatchValue(value=v)) for k, v in (("category", category), ("language", language)) if v]
        flt = qm.Filter(must=must) if must else None
        vec = self.embedder.embed([query])[0]
        dense = self.client.query_points(self.collection, query=vec, limit=top_k * 3, query_filter=flt, with_payload=True).points
        dense_rank = {str(p.id): (i, p.score, p.payload) for i, p in enumerate(dense)}
        bm = self._bm25(query)
        if category or language:
            allowed = {d["id"] for d in self._bm25_docs if (not category or d.get("category") == category) and (not language or d.get("language") == language)}
            bm = {k: v for k, v in bm.items() if k in allowed}
        bm_sorted = sorted(bm.items(), key=lambda kv: kv[1], reverse=True)[: top_k * 3]
        bm_rank = {pid: i for i, (pid, _) in enumerate(bm_sorted)}
        payloads = {d["id"]: d for d in self._bm25_docs}

        fused: dict[str, float] = {}
        for pid, (rank, _, _) in dense_rank.items():
            fused[pid] = fused.get(pid, 0) + 1 / (60 + rank)
        for pid, rank in bm_rank.items():
            fused[pid] = fused.get(pid, 0) + 1 / (60 + rank)
        # Structure-aware boost: questions usually mirror the section heading ("How to raise a complaint").
        q_set = set(tokenize(query))
        for pid in fused:
            section = (dense_rank[pid][2] if pid in dense_rank else payloads.get(pid, {})).get("section", "")
            fused[pid] += 0.02 * len(q_set & set(tokenize(section))) / max(1, len(q_set))

        q_tokens = set(tokenize(query))
        results = []
        for pid, score in sorted(fused.items(), key=lambda kv: kv[1], reverse=True)[:top_k]:
            dense_score = dense_rank.get(pid, (None, 0.0, None))[1]
            kw = bm.get(pid, 0.0)
            p = dense_rank[pid][2] if pid in dense_rank else payloads.get(pid, {})
            # Safe-failure relevance gate: most of the question's key words must appear in the passage,
            # or (with OpenAI embeddings) the passage must be semantically close.
            coverage = len(q_tokens & set(tokenize(p.get("text", "")))) / max(1, len(q_tokens))
            semantic_ok = self.embedder.name == "openai" and dense_score >= 0.35
            if not (semantic_ok or (coverage >= 0.5 and kw >= 1.0)):
                continue
            results.append({"id": pid, "score": round(score, 4), "dense_score": round(dense_score, 4), "keyword_score": round(kw, 3),
                            "document_id": p.get("document_id"), "title": p.get("title"), "source": p.get("source"),
                            "category": p.get("category"), "language": p.get("language"),
                            "page_number": p.get("page_number"), "section": p.get("section"), "text": p.get("text")})
        return results


_kb: KnowledgeBase | None = None
_kb_lock = threading.Lock()


def get_kb() -> KnowledgeBase:
    global _kb
    with _kb_lock:
        if _kb is None:
            _kb = KnowledgeBase()
        return _kb
