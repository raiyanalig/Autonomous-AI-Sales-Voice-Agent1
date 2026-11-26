"""Text chunking utilities for splitting documents into overlapping RAG segments."""

from typing import List


def split_text_into_chunks(
    text: str,
    *,
    chunk_size: int = 600,
    overlap: int = 100,
) -> List[str]:
    """Split text into overlapping chunks preferring paragraph/sentence boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    safe_overlap = min(overlap, max(0, chunk_size // 2))
    chunks: List[str] = []
    start = 0
    total_len = len(cleaned)

    while start < total_len:
        end = min(start + chunk_size, total_len)
        if end < total_len:
            # Prefer splitting on paragraph, newline, sentence end, or space.
            split_pos = -1
            for sep in ("\n\n", "\n", ". ", " "):
                candidate = cleaned.rfind(sep, start + (chunk_size // 3), end)
                if candidate != -1:
                    split_pos = candidate + len(sep)
                    break
            if split_pos > start:
                end = split_pos

        segment = cleaned[start:end].strip()
        if segment:
            chunks.append(segment)

        if end >= total_len:
            break
        next_start = max(start + 1, end - safe_overlap)
        start = next_start

    return chunks
