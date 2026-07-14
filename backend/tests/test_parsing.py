import pytest

from app.rag.parsing import UnsupportedFileType, parse_document


def test_parse_txt():
    segments = parse_document("notes.txt", b"Hello, world.\nSecond line.")
    assert len(segments) == 1
    assert "Hello, world." in segments[0].text
    assert segments[0].page is None


def test_parse_markdown():
    segments = parse_document("readme.md", b"# Title\n\nSome **content** here.")
    assert len(segments) == 1
    assert "content" in segments[0].text


def test_parse_empty_text_returns_no_segments():
    assert parse_document("empty.txt", b"   \n  ") == []


def test_unsupported_extension_raises():
    with pytest.raises(UnsupportedFileType):
        parse_document("archive.zip", b"PK\x03\x04")


def test_non_utf8_bytes_do_not_crash():
    # Latin-1 bytes decode with replacement rather than raising.
    segments = parse_document("weird.txt", b"caf\xe9")
    assert len(segments) == 1
