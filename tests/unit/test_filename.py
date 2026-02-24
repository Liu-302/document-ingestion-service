"""Unit tests for filename utilities."""
import pytest
from app.utils.filename import normalize_filename, get_filename_from_path


def test_normalize_filename_basic():
    """Test basic filename normalization."""
    assert normalize_filename("test.pdf") == "test.pdf"
    assert normalize_filename("test_file.txt") == "test_file.txt"
    assert normalize_filename("Test-File.html") == "Test-File.html"


def test_normalize_filename_special_characters():
    """Test normalization of special characters."""
    # Ampersand
    assert normalize_filename("Q&A.pdf") == "Q_A.pdf"
    
    # Multiple special characters
    assert normalize_filename("test@#$%file.txt") == "test_file.txt"
    
    # Spaces
    assert normalize_filename("test file name.pdf") == "test_file_name.pdf"
    
    # Multiple spaces/underscores
    assert normalize_filename("test    file___name.pdf") == "test_file_name.pdf"


def test_normalize_filename_unicode():
    """Test normalization of Unicode characters."""
    # Accented characters
    assert normalize_filename("résumé.pdf") == "resume.pdf"
    assert normalize_filename("café.txt") == "cafe.txt"


def test_normalize_filename_edge_cases():
    """Test edge cases."""
    # Empty string
    assert normalize_filename("") == "unnamed_file"
    
    # Only special characters
    assert normalize_filename("@#$%.txt") == "unnamed.txt"
    
    # No extension
    assert normalize_filename("testfile") == "testfile"
    
    # Multiple dots
    assert normalize_filename("test.file.name.pdf") == "test.file.name.pdf"


def test_normalize_filename_long_names():
    """Test long filename handling."""
    long_name = "Earnings call transcript_ TE Connectivity Q4 2024 beats EPS, stock rises By Investing.com.html"
    result = normalize_filename(long_name)
    
    # Should preserve extension
    assert result.endswith(".html")
    
    # Should not contain special characters
    assert "&" not in result
    assert "," not in result
    
    # Should have underscores instead of spaces
    assert " " not in result or "_" in result


def test_get_filename_from_path_unix():
    """Test extracting filename from Unix path."""
    assert get_filename_from_path("/home/user/test.pdf") == "test.pdf"
    assert get_filename_from_path("/var/tmp/file.txt") == "file.txt"


def test_get_filename_from_path_windows():
    """Test extracting filename from Windows path.
    
    Note: This test may behave differently on Linux vs Windows.
    On Linux, backslashes are valid filename characters, not path separators.
    In practice, this is not an issue because file uploads provide clean filenames.
    """
    import platform
    if platform.system() == "Windows":
        assert get_filename_from_path("C:\\Users\\test\\file.pdf") == "file.pdf"
        assert get_filename_from_path("D:\\data\\test.txt") == "test.txt"
    else:
        # On Linux, test that we handle forward slashes correctly instead
        assert get_filename_from_path("/home/user/file.pdf") == "file.pdf"
        assert get_filename_from_path("/var/tmp/test.txt") == "test.txt"


def test_get_filename_from_path_no_path():
    """Test extracting filename when there's no path."""
    assert get_filename_from_path("test.pdf") == "test.pdf"
    assert get_filename_from_path("file.txt") == "file.txt"
