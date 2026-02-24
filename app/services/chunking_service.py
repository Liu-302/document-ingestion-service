"""Text chunking service for splitting documents into chunks."""
from typing import List

from app.core.config import settings


class ChunkingService:
    """Service for chunking text documents."""
    
    def __init__(
        self,
        chunk_size: int = None,
        chunk_overlap: int = None
    ):
        """Initialize chunking service."""
        self.chunk_size = chunk_size or settings.CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP
    
    def chunk_text(self, text: str, document_id: int) -> List[dict]:
        """
        Chunk text into smaller pieces.
        
        Args:
            text: Text to chunk
            document_id: Document ID for generating chunk IDs
            
        Returns:
            List of chunk dictionaries with:
            - chunk_index: Index of chunk
            - chunk_id: Stable chunk ID
            - text_content: Chunk text content
        """
        if not text:
            return []
        
        chunks = []
        text_length = len(text)
        
        if text_length <= self.chunk_size:
            # Text is smaller than chunk size, return single chunk
            chunk_id = self._generate_chunk_id(document_id, 0)
            chunks.append({
                'chunk_index': 0,
                'chunk_id': chunk_id,
                'text_content': text
            })
            return chunks
        
        # Split text into chunks with overlap
        start = 0
        chunk_index = 0
        
        while start < text_length:
            # Calculate end position
            end = start + self.chunk_size
            
            # Extract chunk
            chunk_text = text[start:end]
            
            # Try to break at sentence boundary if not at end
            if end < text_length:
                # Look for sentence endings
                sentence_endings = ['. ', '.\n', '! ', '!\n', '? ', '?\n']
                best_break = -1
                
                for i in range(len(chunk_text) - 100, len(chunk_text)):  # Last 100 chars
                    for ending in sentence_endings:
                        if chunk_text[i:].startswith(ending):
                            best_break = i + len(ending)
                            break
                    if best_break > 0:
                        break
                
                if best_break > 0:
                    chunk_text = chunk_text[:best_break]
                    end = start + best_break
            
            # Generate chunk ID
            chunk_id = self._generate_chunk_id(document_id, chunk_index)
            
            chunks.append({
                'chunk_index': chunk_index,
                'chunk_id': chunk_id,
                'text_content': chunk_text.strip()
            })
            
            # Move to next chunk (with overlap)
            start = end - self.chunk_overlap
            chunk_index += 1
        
        return chunks
    
    def _generate_chunk_id(self, document_id: int, chunk_index: int) -> str:
        """
        Generate stable chunk ID.
        
        Args:
            document_id: Document ID
            chunk_index: Chunk index
            
        Returns:
            Stable chunk ID string
        """
        return f"doc_{document_id}_chunk_{chunk_index}"
