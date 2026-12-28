"""Store indexed chunks in local Qdrant and return ranked matches to the service."""

from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path

from qdrant_client import QdrantClient, models

from core.models import Chunk, SearchResult
from index.embedder import bm25, document_text, keyword_text


class VectorStore:
    def __init__(self, directory: Path, repo_id: str, *, new_snapshot: bool = False) -> None:
        # Local Qdrant locks an entire directory, even for unrelated collections.
        if not repo_id.isalnum():
            raise ValueError("Invalid snapshot ID")
        snapshot = directory / "snapshots" / repo_id
        if new_snapshot:
            snapshot.mkdir(parents=True, exist_ok=False)
        # Older snapshots share a directory and remain readable without re-indexing.
        storage = snapshot if snapshot.is_dir() else directory / "qdrant"
        self.client = QdrantClient(path=str(storage))
        self.collection = f"repo_{repo_id}"
        self.keywords = f"bm25_{repo_id}"

    def close(self) -> None:
        self.client.close()

    def save(self, chunks: list[Chunk], vectors: list[list[float]], offset: int) -> None:
        if not vectors or len(chunks) != len(vectors):
            raise ValueError("Expected one vector per chunk")
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection,
                vectors_config=models.VectorParams(
                    size=len(vectors[0]), distance=models.Distance.COSINE
                ),
            )
        points = [
            models.PointStruct(id=i, vector=vector, payload=asdict(chunk))
            for i, (chunk, vector) in enumerate(zip(chunks, vectors), start=offset)
        ]
        self.client.upsert(self.collection, points=points, wait=True)

    def delete(self) -> None:
        for name in (self.keywords, self.collection):
            if self.client.collection_exists(name):
                self.client.delete_collection(name)

    def iter_chunks(self) -> Iterator[Chunk]:
        """Read in numeric insertion order, keeping each file together."""
        offset = None
        while True:
            records, offset = self.client.scroll(
                self.collection, offset=offset, limit=128, with_payload=True, with_vectors=False
            )
            for record in records:
                yield Chunk(**record.payload)
            if offset is None:
                break

    def ensure_keywords(self) -> None:
        # Snapshots are immutable. An incomplete build can resume by upserting the same IDs.
        if self.client.collection_exists(self.keywords):
            if self.client.count(self.keywords).count == self.client.count(self.collection).count:
                return
        else:
            self.client.create_collection(
                self.keywords, vectors_config={},
                sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
            )
        offset = None
        while True:
            records, offset = self.client.scroll(
                self.collection, offset=offset, limit=64, with_payload=True, with_vectors=False
            )
            if not records:
                break
            texts = [keyword_text(document_text(Chunk(**r.payload))) for r in records]
            points = [
                models.PointStruct(
                    id=record.id,
                    vector={"bm25": models.SparseVector(
                        indices=vector.indices.tolist(), values=vector.values.tolist()
                    )},
                )
                for record, vector in zip(records, bm25().embed(texts), strict=True)
            ]
            self.client.upsert(self.keywords, points=points, wait=True)
            if offset is None:
                break

    def keyword_search(self, question: str, limit: int = 30) -> list[SearchResult]:
        self.ensure_keywords()
        vector = next(iter(bm25().query_embed(keyword_text(question))))
        if not len(vector.indices):
            return []
        hits = self.client.query_points(
            self.keywords, using="bm25", limit=limit, with_payload=False,
            query=models.SparseVector(indices=vector.indices.tolist(), values=vector.values.tolist()),
        ).points
        if not hits:
            return []
        records = self.client.retrieve(self.collection, ids=[hit.id for hit in hits])
        chunks = {r.id: Chunk(**r.payload) for r in records}
        return [SearchResult(chunks[hit.id], hit.score) for hit in hits]

    def search(self, vector: list[float], limit: int = 8) -> list[SearchResult]:
        hits = self.client.query_points(
            self.collection, query=vector, limit=limit, with_payload=True
        ).points
        return [SearchResult(Chunk(**hit.payload), hit.score) for hit in hits]
