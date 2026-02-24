"""Tests for URL normalization utilities."""
import pytest

from app.utils.url_normalizer import normalize_sec_url


class TestNormalizeSECUrl:
    """Tests for SEC URL normalization."""
    
    def test_xbrl_viewer_url_conversion(self):
        """Test conversion of XBRL viewer URL to plain text."""
        # Apple 10-Q XBRL viewer
        original = "https://www.sec.gov/ix?doc=/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm"
        expected = "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/0000320193-25-000079.txt"
        
        result_url, note = normalize_sec_url(original)
        
        assert result_url == expected
        assert "XBRL viewer" in note
        assert "plain text" in note
    
    def test_xbrl_viewer_url_tesla(self):
        """Test conversion of Tesla XBRL viewer URL."""
        original = "https://www.sec.gov/ix?doc=/Archives/edgar/data/1318605/000095017024010467/tsla-20231231.htm"
        expected = "https://www.sec.gov/Archives/edgar/data/1318605/000095017024010467/0000950170-24-010467.txt"
        
        result_url, note = normalize_sec_url(original)
        
        assert result_url == expected
        assert note != ""
    
    def test_htm_filing_conversion(self):
        """Test conversion of .htm SEC filing to .txt."""
        original = "https://www.sec.gov/Archives/edgar/data/1318605/000095017024010467/tsla-20231231.htm"
        expected = "https://www.sec.gov/Archives/edgar/data/1318605/000095017024010467/0000950170-24-010467.txt"
        
        result_url, note = normalize_sec_url(original)
        
        assert result_url == expected
        assert "plain text" in note
    
    def test_plain_text_url_unchanged(self):
        """Test that plain text URLs are not modified."""
        original = "https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/0000320193-23-000106.txt"
        
        result_url, note = normalize_sec_url(original)
        
        assert result_url == original
        assert note == ""
    
    def test_non_sec_url_unchanged(self):
        """Test that non-SEC URLs are not modified."""
        original = "https://example.com/document.pdf"
        
        result_url, note = normalize_sec_url(original)
        
        assert result_url == original
        assert note == ""
    
    def test_sec_pdf_url_unchanged(self):
        """Test that SEC PDF URLs are not modified."""
        original = "https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.pdf"
        
        result_url, note = normalize_sec_url(original)
        
        assert result_url == original
        assert note == ""
    
    def test_xbrl_viewer_with_different_cik_lengths(self):
        """Test XBRL viewer URLs with different CIK lengths."""
        # CIK with leading zeros preserved
        original = "https://www.sec.gov/ix?doc=/Archives/edgar/data/0000320193/000032019325000079/aapl-20250927.htm"
        
        result_url, note = normalize_sec_url(original)
        
        assert "/0000320193/" in result_url or "/320193/" in result_url
        assert result_url.endswith(".txt")
        assert note != ""
