from pathlib import Path

from app.rag.retriever import RAGRetriever


ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_BASE = ROOT / "knowledge-base"


def main():
    retriever = RAGRetriever(
        knowledge_base_path=KNOWLEDGE_BASE,
    )

    count = retriever.index()

    print(f"Indexed {count} knowledge-base chunks.")


if __name__ == "__main__":
    main()