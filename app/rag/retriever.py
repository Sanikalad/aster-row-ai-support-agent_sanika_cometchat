from dataclasses import dataclass
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from app.rag.ingest import load_knowledge_base
from app.rag.models import DocumentChunk


@dataclass
class RetrievedChunk:
    chunk: DocumentChunk
    score: float


class RAGRetriever:
    """
    Handles knowledge-base indexing and semantic retrieval.

    Retrieval combines:
    1. Semantic similarity using local SentenceTransformers embeddings.
    2. Deterministic authority ranking.
    3. Lexical relevance, with extra weight for matching headings.

    Active, official, customer-facing documents are preferred over
    superseded or internal content.
    """

    def __init__(
        self,
        knowledge_base_path: str | Path,
        collection_name: str = "aster_row_knowledge",
        persist_directory: str = ".chroma",
        embedding_model: str = "all-MiniLM-L6-v2",
    ):
        self.knowledge_base_path = Path(
            knowledge_base_path
        )

        self.embedding_model = SentenceTransformer(
            embedding_model
        )

        self.chroma_client = chromadb.PersistentClient(
            path=persist_directory
        )

        self.collection = (
            self.chroma_client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        )

    def _embed(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        """Generate local embeddings."""

        embeddings = self.embedding_model.encode(
            texts,
            normalize_embeddings=True,
        )

        return embeddings.tolist()

    def index(self) -> int:
        """Load and index all knowledge-base chunks."""

        chunks = load_knowledge_base(
            self.knowledge_base_path
        )

        if not chunks:
            raise ValueError(
                "No knowledge-base chunks found."
            )

        embeddings = self._embed(
            [chunk.text for chunk in chunks]
        )

        self.collection.upsert(
            ids=[
                chunk.chunk_id
                for chunk in chunks
            ],
            embeddings=embeddings,
            documents=[
                chunk.text
                for chunk in chunks
            ],
            metadatas=[
                {
                    "filename": chunk.filename,
                    "heading": chunk.heading,
                    "document_id": chunk.document_id,
                    "status": chunk.status,
                    "audience": chunk.audience,
                    "policy_authority": (
                        chunk.policy_authority
                    ),
                }
                for chunk in chunks
            ],
        )

        return len(chunks)

    @staticmethod
    def _authority_bonus(
        chunk: DocumentChunk,
    ) -> float:
        """
        Prefer authoritative customer-facing sources.
        """

        bonus = 0.0

        # Active documents are preferred.
        if chunk.status == "active":
            bonus += 0.30

        # Official company content is preferred.
        if chunk.policy_authority == "official":
            bonus += 0.20

        # Customer-facing content is preferred.
        if chunk.audience == "customer":
            bonus += 0.20

        # Superseded content gets penalized.
        if chunk.is_superseded:
            bonus -= 0.50

        # Internal content gets penalized.
        if chunk.is_internal:
            bonus -= 0.50

        # Explicitly non-customer-answering content gets penalized.
        if chunk.metadata.get(
            "customer_answering"
        ) is False:
            bonus -= 0.50

        return bonus

    @staticmethod
    def _lexical_bonus(
        query: str,
        chunk: DocumentChunk,
    ) -> float:
        """
        Give a small relevance boost when query words occur
        in the chunk heading or body.

        Heading matches receive more weight because headings
        identify the specific section being discussed.
        """

        query_terms = {
            term.lower().strip(".,?!")
            for term in query.split()
            if len(
                term.lower().strip(".,?!")
            ) >= 3
        }

        # Include both heading and body.
        searchable_text = (
            f"{chunk.heading} {chunk.text}"
        )

        chunk_terms = {
            term.lower().strip(".,?!")
            for term in searchable_text.split()
            if len(
                term.lower().strip(".,?!")
            ) >= 3
        }

        overlap = query_terms.intersection(
            chunk_terms
        )

        # Give headings their own stronger relevance signal.
        heading_terms = {
            term.lower().strip(".,?!")
            for term in chunk.heading.split()
            if len(
                term.lower().strip(".,?!")
            ) >= 3
        }

        heading_overlap = query_terms.intersection(
            heading_terms
        )

        heading_bonus = min(
            len(heading_overlap) * 0.20,
            0.60,
        )

        body_bonus = min(
            len(overlap) * 0.03,
            0.15,
        )

        return heading_bonus + body_bonus

    def retrieve(
        self,
        query: str,
        n_results: int = 5,
    ) -> list[RetrievedChunk]:
        """
        Retrieve relevant chunks.

        A larger candidate set is retrieved from Chroma first,
        then deterministic authority and lexical signals are
        used to rerank the candidates.
        """

        # Retrieve more candidates than we finally return.
        candidate_count = max(
            n_results * 3,
            10,
        )

        query_embedding = self._embed(
            [query]
        )[0]

        results = self.collection.query(
            query_embeddings=[
                query_embedding
            ],
            n_results=candidate_count,
            include=[
                "documents",
                "metadatas",
                "distances",
            ],
        )

        # Reload source chunks so we retain the complete
        # DocumentChunk metadata and citation information.
        chunks = load_knowledge_base(
            self.knowledge_base_path
        )

        chunk_lookup = {
            chunk.chunk_id: chunk
            for chunk in chunks
        }

        retrieved: list[RetrievedChunk] = []

        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]
        ids = results["ids"][0]

        for (
            chunk_id,
            document,
            metadata,
            distance,
        ) in zip(
            ids,
            documents,
            metadatas,
            distances,
        ):
            chunk = chunk_lookup.get(
                chunk_id
            )

            if chunk is None:
                continue

            # Chroma cosine distance:
            # smaller distance = more similar.
            semantic_score = (
                1.0 - float(distance)
            )

            authority_bonus = (
                self._authority_bonus(chunk)
            )

            lexical_bonus = (
                self._lexical_bonus(
                    query,
                    chunk,
                )
            )

            final_score = (
                semantic_score
                + authority_bonus
                + lexical_bonus
            )

            retrieved.append(
                RetrievedChunk(
                    chunk=chunk,
                    score=final_score,
                )
            )

        # Highest final score first.
        retrieved.sort(
            key=lambda result: result.score,
            reverse=True,
        )

        return retrieved[:n_results]