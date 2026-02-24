"""Unit tests for hashing utilities."""
import pytest

from app.utils.hashing import compute_hash, compute_file_hash


def test_compute_hash_string():
    """Test hash computation for string."""
    text = "Hello, World!"
    hash_result = compute_hash(text)
    
    assert len(hash_result) == 64  # SHA256 produces 64 hex chars
    assert hash_result == compute_hash(text)  # Deterministic


def test_compute_hash_bytes():
    """Test hash computation for bytes."""
    data = b"Hello, World!"
    hash_result = compute_hash(data)
    
    assert len(hash_result) == 64
    assert hash_result == compute_hash(data)  # Deterministic


def test_compute_file_hash():
    """Test file hash computation."""
    from io import BytesIO
    
    content = b"This is test file content"
    file_obj = BytesIO(content)
    
    hash_result = compute_file_hash(file_obj)
    
    assert len(hash_result) == 64
    assert hash_result == compute_hash(content)  # Should match content hash


def test_hash_idempotency():
    """Test that same content produces same hash."""
    text = "Test content"
    hash1 = compute_hash(text)
    hash2 = compute_hash(text)
    
    assert hash1 == hash2
