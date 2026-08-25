from pathlib import Path

from app.rag.ingest import load_knowledge_base


ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_BASE = ROOT / "knowledge-base"


def test_knowledge_base_loads_documents():
    chunks = load_knowledge_base(KNOWLEDGE_BASE)

    assert chunks
    assert len(chunks) > 14


def test_current_returns_policy_is_authoritative():
    chunks = load_knowledge_base(KNOWLEDGE_BASE)

    returns_chunks = [
        chunk
        for chunk in chunks
        if chunk.filename == "01-returns-policy-current.md"
    ]

    assert returns_chunks

    assert all(
        chunk.is_customer_authoritative
        for chunk in returns_chunks
    )


def test_legacy_returns_policy_is_not_authoritative():
    chunks = load_knowledge_base(KNOWLEDGE_BASE)

    legacy_chunks = [
        chunk
        for chunk in chunks
        if chunk.filename == "02-returns-policy-legacy.md"
    ]

    assert legacy_chunks

    assert all(
        not chunk.is_customer_authoritative
        for chunk in legacy_chunks
    )

    assert all(
        chunk.is_superseded
        for chunk in legacy_chunks
    )


def test_internal_migration_notes_are_not_customer_authoritative():
    chunks = load_knowledge_base(KNOWLEDGE_BASE)

    internal_chunks = [
        chunk
        for chunk in chunks
        if chunk.filename == "14-internal-content-migration-notes.md"
    ]

    assert internal_chunks

    assert all(
        chunk.is_internal
        for chunk in internal_chunks
    )

    assert all(
        not chunk.is_customer_authoritative
        for chunk in internal_chunks
    )


def test_chunks_preserve_heading_and_filename():
    chunks = load_knowledge_base(KNOWLEDGE_BASE)

    return_window_chunks = [
        chunk
        for chunk in chunks
        if (
            chunk.filename
            == "01-returns-policy-current.md"
            and chunk.heading
            == "Standard return window"
        )
    ]

    assert len(return_window_chunks) == 1

    chunk = return_window_chunks[0]

    assert "30 calendar days" in chunk.text

    assert chunk.citation == (
        "01-returns-policy-current.md"
        " — Standard return window"
    )


def test_retrieval_finds_return_window():
    from app.rag.retriever import RAGRetriever

    retriever = RAGRetriever(
        knowledge_base_path=KNOWLEDGE_BASE,
        collection_name="test_returns_retrieval",
        persist_directory=".chroma-test",
    )

    retriever.index()

    results = retriever.retrieve(
        "What is the standard return window?",
        n_results=5,
    )

    assert results

    top_result = results[0]

    assert top_result.chunk.filename == (
        "01-returns-policy-current.md"
    )

    assert top_result.chunk.heading == (
        "Standard return window"
    )