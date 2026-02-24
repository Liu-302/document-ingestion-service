"""Document parsing service for extracting text from various formats."""
import io
from abc import ABC, abstractmethod
from typing import BinaryIO, Optional

import pdfplumber
from bs4 import BeautifulSoup


class ParserBase(ABC):
    """Base class for document parsers."""
    
    @abstractmethod
    def parse(self, file_obj: BinaryIO) -> str:
        """Parse document and return extracted text."""
        pass
    
    @abstractmethod
    def get_parser_name(self) -> str:
        """Get parser name."""
        pass


class PDFParser(ParserBase):
    """PDF document parser using pdfplumber."""
    
    def parse(self, file_obj: BinaryIO) -> str:
        """Parse PDF and extract text."""
        try:
            file_obj.seek(0)
            text_parts = []
            
            with pdfplumber.open(file_obj) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
            
            return '\n\n'.join(text_parts)
        except Exception as e:
            raise ValueError(f"Failed to parse PDF: {str(e)}")
    
    def parse_streaming(self, file_obj: BinaryIO, chunk_size: int = 8192) -> str:
        """Parse PDF using streaming approach and extract text."""
        try:
            file_obj.seek(0)
            text_parts = []
            
            with pdfplumber.open(file_obj) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
            
            return '\n\n'.join(text_parts)
        except Exception as e:
            raise ValueError(f"Failed to parse PDF: {str(e)}")
    
    def get_parser_name(self) -> str:
        """Get parser name."""
        return "pdfplumber"


class HTMLParser(ParserBase):
    """HTML document parser using BeautifulSoup."""
    
    def parse(self, file_obj: BinaryIO) -> str:
        """Parse HTML and extract text."""
        try:
            file_obj.seek(0)
            content = file_obj.read().decode('utf-8', errors='ignore')
            
            soup = BeautifulSoup(content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Extract text
            text = soup.get_text()
            
            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = '\n'.join(chunk for chunk in chunks if chunk)
            
            return text
        except Exception as e:
            raise ValueError(f"Failed to parse HTML: {str(e)}")
    
    def parse_streaming(self, file_obj: BinaryIO, chunk_size: int = 8192) -> str:
        """Parse HTML using streaming approach and extract text."""
        try:
            # For HTML, streaming doesn't provide significant benefits
            # since we need the complete document to build the DOM tree
            return self.parse(file_obj)
        except Exception as e:
            raise ValueError(f"Failed to parse HTML: {str(e)}")
    
    def get_parser_name(self) -> str:
        """Get parser name."""
        return "beautifulsoup4"


class TXTParser(ParserBase):
    """Plain text document parser."""
    
    def parse(self, file_obj: BinaryIO) -> str:
        """Parse plain text file."""
        try:
            file_obj.seek(0)
            content = file_obj.read()
            
            # Try to decode as UTF-8, fallback to latin-1
            try:
                text = content.decode('utf-8')
            except UnicodeDecodeError:
                text = content.decode('latin-1', errors='ignore')
            
            return text
        except Exception as e:
            raise ValueError(f"Failed to parse TXT: {str(e)}")
    
    def parse_streaming(self, file_obj: BinaryIO, chunk_size: int = 8192) -> str:
        """Parse plain text file using streaming approach."""
        try:
            file_obj.seek(0)
            chunks = []
            while True:
                chunk = file_obj.read(chunk_size)
                if not chunk:
                    break
                # Try to decode each chunk
                try:
                    chunks.append(chunk.decode('utf-8'))
                except UnicodeDecodeError:
                    chunks.append(chunk.decode('latin-1', errors='ignore'))
            
            return ''.join(chunks)
        except Exception as e:
            raise ValueError(f"Failed to parse TXT: {str(e)}")
    
    def get_parser_name(self) -> str:
        """Get parser name."""
        return "text_plain"


class ParserService:
    """Service for selecting and using appropriate parsers."""
    
    PARSERS = {
        'pdf': PDFParser,
        'html': HTMLParser,
        'htm': HTMLParser,
        'txt': TXTParser,
    }
    
    @classmethod
    def get_parser(cls, file_extension: str) -> ParserBase:
        """
        Get appropriate parser for file extension.
        
        Args:
            file_extension: File extension (e.g., 'pdf', 'html', 'txt')
            
        Returns:
            Parser instance
            
        Raises:
            ValueError: If no parser is available for the extension
        """
        ext = file_extension.lower().lstrip('.')
        
        parser_class = cls.PARSERS.get(ext)
        if not parser_class:
            raise ValueError(f"No parser available for extension: {file_extension}")
        
        return parser_class()
    
    @classmethod
    def get_parser_for_filename(cls, filename: str) -> ParserBase:
        """
        Get parser based on filename.
        
        Args:
            filename: Filename with extension
            
        Returns:
            Parser instance
        """
        import os
        _, ext = os.path.splitext(filename)
        return cls.get_parser(ext)
    
    @classmethod
    def parse_file(cls, file_obj: BinaryIO, file_extension: str) -> tuple[str, str]:
        """
        Parse file and return extracted text and parser name.
        
        Args:
            file_obj: File-like object
            file_extension: File extension
            
        Returns:
            Tuple of (extracted_text, parser_name)
        """
        parser = cls.get_parser(file_extension)
        text = parser.parse(file_obj)
        parser_name = parser.get_parser_name()
        return text, parser_name
    
    @classmethod
    def parse_file_streaming(cls, file_obj: BinaryIO, file_extension: str, chunk_size: int = 8192) -> tuple[str, str]:
        """
        Parse file using streaming approach and return extracted text and parser name.
        
        Args:
            file_obj: File-like object
            file_extension: File extension
            chunk_size: Size of chunks to read at a time (default: 8KB)
            
        Returns:
            Tuple of (extracted_text, parser_name)
        """
        parser = cls.get_parser(file_extension)
        text = parser.parse_streaming(file_obj, chunk_size=chunk_size)
        parser_name = parser.get_parser_name()
        return text, parser_name
