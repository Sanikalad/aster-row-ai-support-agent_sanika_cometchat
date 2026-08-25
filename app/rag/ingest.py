from pathlib import Path
from typing import Any

import frontmatter

from app.rag.models import DocumentChunk


def split_into_sections(content: str) -> list[tuple[str, str]]:
    """
    Split Markdown content by ## headings.

    Returns:
        [(heading, section_text), ...]
    """
    lines = content.splitlines()

    sections: list[tuple[str, str]] = []

    current_heading = "Document Overview"
    current_lines: list[str] = []

    for line in lines:
        if line.startswith("## "):
            if current_lines:
                text = "\n".join(current_lines).strip()
                if text:
                    sections.append((current_heading, text))

            current_heading = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        text = "\n".join(current_lines).strip()
        if text:
            sections.append((current_heading, text))

    return sections


def load_markdown_file(path: Path) -> list[DocumentChunk]:
    """
    Load one Markdown knowledge-base document and convert its sections
    into searchable chunks.
    """
    post = frontmatter.load(path)

    metadata: dict[str, Any] = dict(post.metadata)
    filename = path.name

    sections = split_into_sections(post.content)

    chunks: list[DocumentChunk] = []

    for index, (heading, text) in enumerate(sections):
        chunk_id = f"{filename}::chunk-{index}"

        chunks.append(
            DocumentChunk(
                chunk_id=chunk_id,
                text=text,
                filename=filename,
                heading=heading,
                metadata=metadata.copy(),
            )
        )

    return chunks


def load_knowledge_base(directory: str | Path) -> list[DocumentChunk]:
    """
    Load every Markdown document in the knowledge-base directory.
    """
    directory = Path(directory)

    if not directory.exists():
        raise FileNotFoundError(
            f"Knowledge-base directory does not exist: {directory}"
        )

    chunks: list[DocumentChunk] = []

    for path in sorted(directory.glob("*.md")):
        chunks.extend(load_markdown_file(path))

    return chunks