"""RAG pipeline over HR/IT policy markdown documents using ChromaDB + Gemini embeddings."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re

import chromadb
from google import genai
from google.genai import types

from app.config import Settings, get_settings

COLLECTION_NAME = "hr_it_policies"


@dataclass
class PolicyChunk:
    chunk_id: str
    source_file: str
    doc_title: str
    doc_id: str
    section: str
    content: str


@dataclass
class RetrievalHit:
    source_file: str
    doc_title: str
    doc_id: str
    section: str
    content: str
    score: float  # cosine similarity in [0, 1]


def _parse_markdown_sections(file_path: Path) -> list[PolicyChunk]:
    """Split a policy markdown file into clean, source-attributed chunks by `## ` heading."""
    raw = file_path.read_text(encoding="utf-8").strip()
    lines = raw.splitlines()

    doc_title = file_path.stem.replace("_", " ").title()
    doc_id = "UNKNOWN"
    for line in lines[:12]:
        if line.startswith("# "):
            doc_title = line[2:].strip()
        m = re.search(r"\*\*Document ID:\*\*\s*([A-Z0-9\-]+)", line)
        if m:
            doc_id = m.group(1)

    parts = re.split(r"(?m)^##\s+", raw)
    chunks: list[PolicyChunk] = []
    for idx, part in enumerate(parts):
        part = part.strip()
        if not part:
            continue
        if idx == 0:
            # Skip metadata-only header block if short
            if len(part.splitlines()) <= 6:
                continue
            section = "Overview"
            body = part
        else:
            split_lines = part.splitlines()
            section = split_lines[0].strip()
            body = "\n".join(split_lines[1:]).strip()
            if not body:
                continue

        digest = hashlib.sha1(f"{file_path.name}:{section}:{body}".encode("utf-8")).hexdigest()[:12]
        chunks.append(
            PolicyChunk(
                chunk_id=f"{file_path.stem}_{idx}_{digest}",
                source_file=file_path.name,
                doc_title=doc_title,
                doc_id=doc_id,
                section=section,
                content=f"[{doc_title} | {doc_id} | Section: {section}]\n{body}",
            )
        )
    return chunks


class PolicyRAG:
    """ChromaDB-backed vector store for HR and IT policy documents."""

    def __init__(self, settings: Settings | None = None, client: genai.Client | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = client
        self.settings.chroma_persist_dir.mkdir(parents=True, exist_ok=True)
        self.chroma = chromadb.PersistentClient(path=str(self.settings.chroma_persist_dir))
        self.collection = self.chroma.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def client(self) -> genai.Client:
        if self._client is None:
            if not self.settings.gemini_api_key:
                raise RuntimeError("GEMINI_API_KEY is not configured. Add it to your .env file.")
            self._client = genai.Client(api_key=self.settings.gemini_api_key)
        return self._client

    def _embed_texts(self, texts: list[str], task_type: str) -> list[list[float]]:
        """Embed texts using Gemini Embedding API (`gemini-embedding-001`)."""
        vectors: list[list[float]] = []
        batch_size = 16
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            res = self.client.models.embed_content(
                model=self.settings.gemini_embedding_model,
                contents=batch,
                config=types.EmbedContentConfig(task_type=task_type),
            )
            for emb in res.embeddings:
                vectors.append(list(emb.values))
        return vectors

    def load_all_chunks(self) -> list[PolicyChunk]:
        chunks: list[PolicyChunk] = []
        for md_file in sorted(self.settings.docs_dir.glob("*.md")):
            chunks.extend(_parse_markdown_sections(md_file))
        return chunks

    def ingest(self, force: bool = False) -> int:
        """Index policy documents into ChromaDB. Skips re-embedding if already up to date."""
        chunks = self.load_all_chunks()
        if not chunks:
            return 0

        existing_ids = set(self.collection.get(include=[])["ids"])
        desired_ids = {c.chunk_id for c in chunks}

        if not force and existing_ids == desired_ids:
            return len(chunks)

        if existing_ids:
            self.collection.delete(ids=list(existing_ids))

        embeddings = self._embed_texts([c.content for c in chunks], task_type="RETRIEVAL_DOCUMENT")
        self.collection.add(
            ids=[c.chunk_id for c in chunks],
            documents=[c.content for c in chunks],
            embeddings=embeddings,
            metadatas=[
                {
                    "source_file": c.source_file,
                    "doc_title": c.doc_title,
                    "doc_id": c.doc_id,
                    "section": c.section,
                }
                for c in chunks
            ],
        )
        return len(chunks)

    def search(self, query: str, top_k: int = 4) -> list[RetrievalHit]:
        """Semantic search returning top-k policy chunks with cosine similarity scores."""
        if self.collection.count() == 0:
            self.ingest()

        query_vec = self._embed_texts([query], task_type="RETRIEVAL_QUERY")[0]
        res = self.collection.query(
            query_embeddings=[query_vec],
            n_results=min(top_k, max(1, self.collection.count())),
            include=["documents", "metadatas", "distances"],
        )

        hits: list[RetrievalHit] = []
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        for doc, meta, dist in zip(docs, metas, dists):
            score = max(0.0, round(1.0 - float(dist), 3))
            hits.append(
                RetrievalHit(
                    source_file=meta.get("source_file", "unknown.md"),
                    doc_title=meta.get("doc_title", "Policy"),
                    doc_id=meta.get("doc_id", "UNKNOWN"),
                    section=meta.get("section", "General"),
                    content=doc,
                    score=score,
                )
            )
        return hits

    def format_hits_for_agent(self, hits: list[RetrievalHit]) -> dict:
        return {
            "matches": [
                {
                    "source_file": h.source_file,
                    "doc_id": h.doc_id,
                    "doc_title": h.doc_title,
                    "section": h.section,
                    "similarity": h.score,
                    "content": h.content,
                }
                for h in hits
            ]
        }


if __name__ == "__main__":
    rag = PolicyRAG()
    count = rag.ingest(force=True)
    print(f"Indexed {count} policy chunks into {rag.settings.chroma_persist_dir}")
