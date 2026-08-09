from app.services.document_processor import chunk_text


def test_chunk_text_empty_string():
    assert chunk_text("") == []


def test_chunk_text_short_text_single_chunk():
    text = "This is a short document."
    chunks = chunk_text(text, chunk_size=800, overlap=150)
    assert len(chunks) == 1
    assert chunks[0] == text


def test_chunk_text_long_text_multiple_chunks():
    # Build text longer than one chunk to force splitting
    text = " ".join([f"word{i}" for i in range(500)])
    chunks = chunk_text(text, chunk_size=200, overlap=50)
    assert len(chunks) > 1
    # Every chunk should be non-empty and within a reasonable bound of chunk_size
    for chunk in chunks:
        assert len(chunk) > 0
        assert len(chunk) <= 250  # chunk_size + a little slack for boundary snapping


def test_chunk_text_reconstructs_all_words():
    text = " ".join([f"word{i}" for i in range(100)])
    chunks = chunk_text(text, chunk_size=100, overlap=20)
    combined = " ".join(chunks)
    for i in range(100):
        assert f"word{i}" in combined
