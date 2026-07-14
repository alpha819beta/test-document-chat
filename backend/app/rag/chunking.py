"""Chunking.

A boundary-aware sliding window: fixed-size character windows with overlap,
but each window end is snapped back to the nearest natural boundary
(paragraph > line > sentence > word) so we don't cut mid-sentence. Overlap
preserves context that straddles a boundary.

Character-based on purpose: it's deterministic, dependency-free, and fast at
ingest time. (~4 chars ≈ 1 token for English.) A token-aware splitter would be
marginally better for packing the LLM context window but adds cost/complexity;
documented as a future improvement.
"""

from dataclasses import dataclass

from .parsing import Segment

# Ordered by preference: break at the strongest boundary available.
_BOUNDARIES = ["\n\n", "\n", ". ", "? ", "! ", "; ", " "]
# How far back from the hard cutoff we're willing to look for a clean boundary.
_LOOKBACK = 300


@dataclass
class Chunk:
    text: str
    chunk_index: int
    page: int | None = None


def _find_boundary(text: str, start: int, end: int) -> int:
    """Return an index in (start, end] to cut at, preferring natural boundaries."""
    window_start = max(start, end - _LOOKBACK)
    for sep in _BOUNDARIES:
        idx = text.rfind(sep, window_start, end)
        if idx != -1 and idx > start:
            return idx + len(sep)
    return end


def split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    text = text.replace("\r\n", "\n").strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    # Guard against pathological configs (overlap >= size would not advance).
    overlap = min(chunk_overlap, chunk_size // 2)

    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            end = _find_boundary(text, start, end)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return chunks


def chunk_segments(
    segments: list[Segment], chunk_size: int, chunk_overlap: int
) -> list[Chunk]:
    """Split every segment, preserving page provenance and a global index."""
    chunks: list[Chunk] = []
    idx = 0
    for seg in segments:
        for piece in split_text(seg.text, chunk_size, chunk_overlap):
            chunks.append(Chunk(text=piece, chunk_index=idx, page=seg.page))
            idx += 1
    return chunks
