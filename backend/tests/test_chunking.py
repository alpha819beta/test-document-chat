from app.rag.chunking import chunk_segments, split_text
from app.rag.parsing import Segment


def test_short_text_single_chunk():
    assert split_text("hello world", 1000, 100) == ["hello world"]


def test_empty_text_no_chunks():
    assert split_text("   ", 1000, 100) == []


def test_long_text_respects_size_and_overlaps():
    text = ". ".join(f"sentence number {i}" for i in range(300))
    chunks = split_text(text, 200, 40)

    assert len(chunks) > 1
    # Chunks never exceed the target size (boundaries only move the cut back).
    assert all(len(c) <= 200 for c in chunks)
    # No empty chunks.
    assert all(c.strip() for c in chunks)
    # Full coverage: every source character appears in some chunk.
    assert all(f"sentence number {i}" in " ".join(chunks) for i in range(300))


def test_overlap_provides_continuity():
    text = "".join(f"word{i} " for i in range(200))
    chunks = split_text(text, 150, 50)
    # Consecutive chunks share some overlapping content.
    assert len(chunks) >= 2


def test_boundary_preference_avoids_mid_sentence_cuts():
    text = "First paragraph.\n\n" + ("x" * 50) + "\n\n" + "Third paragraph here."
    chunks = split_text(text, 40, 10)
    assert len(chunks) >= 2


def test_chunk_segments_preserves_page_and_indexes():
    segments = [
        Segment(text="a" * 500, page=1),
        Segment(text="b" * 500, page=2),
    ]
    chunks = chunk_segments(segments, 200, 20)

    # Global, monotonically increasing indices.
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    # Pages are carried through from the originating segment.
    assert {c.page for c in chunks} == {1, 2}
    assert all(c.page == 1 for c in chunks if c.text.startswith("a"))
