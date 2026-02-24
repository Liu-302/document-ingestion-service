"""Utility functions for content hashing."""
import hashlib
from typing import BinaryIO, Union


def compute_hash(content: Union[bytes, str]) -> str:
    """
    Compute SHA256 hash of content.
    
    Args:
        content: Content as bytes or string
        
    Returns:
        Hex digest of SHA256 hash
    """
    if isinstance(content, str):
        content = content.encode('utf-8')
    
    return hashlib.sha256(content).hexdigest()


def compute_file_hash(file_obj: BinaryIO, chunk_size: int = 8192) -> str:
    """
    Compute SHA256 hash of a file object with configurable chunk size.
    
    Args:
        file_obj: File-like object (must support read())
        chunk_size: Size of chunks to read at a time (default: 8KB)
        
    Returns:
        Hex digest of SHA256 hash
    """
    sha256 = hashlib.sha256()
    
    # Reset file pointer to beginning
    file_obj.seek(0)
    
    # Read file in configurable chunks
    while True:
        chunk = file_obj.read(chunk_size)
        if not chunk:
            break
        sha256.update(chunk)
    
    # Reset file pointer to beginning again
    file_obj.seek(0)
    
    return sha256.hexdigest()
