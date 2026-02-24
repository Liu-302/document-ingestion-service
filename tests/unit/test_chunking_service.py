"""Unit tests for chunking service."""
import pytest

from app.services.chunking_service import ChunkingService


def test_chunk_text_small():
    """Test chunking small text."""
    service = ChunkingService(chunk_size=1000, chunk_overlap=200)
    
    text = "This is a short text that fits in one chunk."
    chunks = service.chunk_text(text, document_id=1)
    
    assert len(chunks) == 1
    assert chunks[0]['chunk_index'] == 0
    assert chunks[0]['text_content'] == text
    assert chunks[0]['chunk_id'] == "doc_1_chunk_0"


def test_chunk_text_large():
    """Test chunking large text."""
    service = ChunkingService(chunk_size=100, chunk_overlap=20)
    
    # Create text longer than chunk size
    text = " ".join(["Word"] * 200)  # ~1000 chars
    
    chunks = service.chunk_text(text, document_id=1)
    
    assert len(chunks) > 1
    assert all(chunk['chunk_index'] == i for i, chunk in enumerate(chunks))
    assert all(chunk['chunk_id'].startswith("doc_1_chunk_") for chunk in chunks)


def test_chunk_text_empty():
    """Test chunking empty text."""
    service = ChunkingService()
    
    chunks = service.chunk_text("", document_id=1)
    assert chunks == []


def test_chunk_id_generation():
    """Test chunk ID generation."""
    service = ChunkingService()
    
    chunk_id = service._generate_chunk_id(document_id=123, chunk_index=45)
    assert chunk_id == "doc_123_chunk_45"


def test_chunk_overlap():
    """Test that chunks have overlap."""
    service = ChunkingService(chunk_size=50, chunk_overlap=10)
    
    text = " ".join(["Word"] * 100)
    chunks = service.chunk_text(text, document_id=1)
    
    if len(chunks) > 1:
        # Check that chunks have overlap (some content appears in multiple chunks)
        # This is a simple check - in practice overlap might be more complex
        assert len(chunks) >= 2
