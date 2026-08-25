from dataclasses import dataclass, field
from typing import Any


@dataclass
class DocumentChunk:
    """
    A searchable chunk from a knowledge-base document.

    The original source metadata is preserved so that retrieval can make
    authority decisions and the final answer can cite the source.
    """

    chunk_id: str
    text: str
    filename: str
    heading: str
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def document_id(self) -> str:
        return str(self.metadata.get("document_id", ""))

    @property
    def status(self) -> str:
        return str(self.metadata.get("status", "")).lower()

    @property
    def audience(self) -> str:
        return str(self.metadata.get("audience", "")).lower()

    @property
    def policy_authority(self) -> str:
        return str(self.metadata.get("policy_authority", "")).lower()

    @property
    def is_customer_authoritative(self) -> bool:
        """
        True only for active, official, customer-facing content.
        """
        return (
            self.status == "active"
            and self.audience == "customer"
            and self.policy_authority == "official"
        )

    @property
    def is_superseded(self) -> bool:
        return self.status == "superseded"

    @property
    def is_internal(self) -> bool:
        return self.audience == "internal"

    @property
    def citation(self) -> str:
        """
        Human-readable source reference required by the assignment.
        """
        return f"{self.filename} — {self.heading}"