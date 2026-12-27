"""Store indexed chunks in local Qdrant and return ranked matches to the service."""

from dataclasses import asdict
from pathlib import Path

from qdrant_client import QdrantClient, models

from core.models import Chunk, SearchResult


class VectorStore:
    def __init__(self, directory: Path, repo_id: str) -> None:
        self.client = QdrantClient(path=str(directory / "qdrant"))
        self.collection = f"repo_{repo_id}"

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
        if self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)

    def search(self, vector: list[float], limit: int = 8) -> list[SearchResult]:
        hits = self.client.query_points(
            self.collection, query=vector, limit=limit, with_payload=True
        ).points
        return [SearchResult(Chunk(**hit.payload), hit.score) for hit in hits]
