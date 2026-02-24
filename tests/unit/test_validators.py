"""Unit tests for validation utilities."""
import pytest

from app.utils.validators import is_safe_url, validate_file_extension, is_private_ip


def test_is_safe_url_public():
    """Test safe public URLs."""
    safe_urls = [
        "https://www.sec.gov/Archives/edgar/data/1318605/000095017023001409/tsla-20221231.htm",
        "https://example.com/document.pdf",
        "http://public-site.com/page.html",
    ]
    
    for url in safe_urls:
        is_safe, error = is_safe_url(url)
        assert is_safe, f"URL should be safe: {url}, error: {error}"


def test_is_safe_url_localhost():
    """Test that localhost URLs are blocked."""
    unsafe_urls = [
        "http://localhost:8080/file.pdf",
        "http://127.0.0.1:8000/test.html",
        "http://0.0.0.0/test",
    ]
    
    for url in unsafe_urls:
        is_safe, error = is_safe_url(url)
        assert not is_safe, f"URL should be unsafe: {url}"
        assert error is not None


def test_is_safe_url_private_ip():
    """Test that private IP URLs are blocked."""
    unsafe_urls = [
        "http://192.168.1.1/file.pdf",
        "http://10.0.0.1/test.html",
        "http://172.16.0.1/document",
    ]
    
    for url in unsafe_urls:
        is_safe, error = is_safe_url(url)
        assert not is_safe, f"URL should be unsafe: {url}"


def test_validate_file_extension():
    """Test file extension validation."""
    assert validate_file_extension("document.pdf", ['.pdf', '.txt', '.html'])
    assert validate_file_extension("file.txt", ['.pdf', '.txt', '.html'])
    assert not validate_file_extension("file.exe", ['.pdf', '.txt', '.html'])
    assert not validate_file_extension("", ['.pdf', '.txt', '.html'])


def test_is_private_ip():
    """Test private IP detection."""
    assert is_private_ip("127.0.0.1")
    assert is_private_ip("192.168.1.1")
    assert is_private_ip("10.0.0.1")
    assert is_private_ip("172.16.0.1")
    assert not is_private_ip("8.8.8.8")
    assert not is_private_ip("1.1.1.1")
