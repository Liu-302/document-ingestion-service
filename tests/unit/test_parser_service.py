"""Unit tests for parser service."""
import pytest
from io import BytesIO

from app.services.parser_service import ParserService, PDFParser, HTMLParser, TXTParser


def test_pdf_parser():
    """Test PDF parser."""
    parser = PDFParser()
    
    # Create a minimal PDF-like content (this is just a test structure)
    # In real tests, you'd use actual PDF bytes
    pdf_content = b"%PDF-1.4\n"
    
    # Note: This test would need actual PDF bytes to work properly
    # For now, we just test that parser exists
    assert parser.get_parser_name() == "pdfplumber"


def test_html_parser():
    """Test HTML parser."""
    parser = HTMLParser()
    
    html_content = b"""
    <html>
        <head><title>Test</title></head>
        <body>
            <h1>Hello World</h1>
            <p>This is a test paragraph.</p>
        </body>
    </html>
    """
    
    file_obj = BytesIO(html_content)
    text = parser.parse(file_obj)
    
    assert "Hello World" in text
    assert "test paragraph" in text
    assert "html" not in text.lower()  # Tags should be removed
    assert parser.get_parser_name() == "beautifulsoup4"


def test_txt_parser():
    """Test plain text parser."""
    parser = TXTParser()
    
    text_content = b"This is plain text content.\nIt has multiple lines."
    
    file_obj = BytesIO(text_content)
    text = parser.parse(file_obj)
    
    assert "This is plain text content" in text
    assert "multiple lines" in text
    assert parser.get_parser_name() == "text_plain"


def test_parser_service_get_parser():
    """Test parser service parser selection."""
    pdf_parser = ParserService.get_parser("pdf")
    assert isinstance(pdf_parser, PDFParser)
    
    html_parser = ParserService.get_parser("html")
    assert isinstance(html_parser, HTMLParser)
    
    txt_parser = ParserService.get_parser("txt")
    assert isinstance(txt_parser, TXTParser)
    
    with pytest.raises(ValueError):
        ParserService.get_parser("unknown")


def test_parser_service_for_filename():
    """Test parser selection by filename."""
    parser = ParserService.get_parser_for_filename("document.pdf")
    assert isinstance(parser, PDFParser)
    
    parser = ParserService.get_parser_for_filename("page.html")
    assert isinstance(parser, HTMLParser)
    
    parser = ParserService.get_parser_for_filename("text.txt")
    assert isinstance(parser, TXTParser)
