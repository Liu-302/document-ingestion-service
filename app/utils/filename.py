"""Filename normalization utilities."""
import re
import unicodedata
from pathlib import Path


def normalize_filename(filename: str) -> str:
    """
    Normalize a filename to be safe for storage and retrieval.
    
    This function:
    - Preserves the original extension
    - Removes or replaces problematic characters
    - Handles Unicode characters
    - Ensures the filename is not empty
    
    Args:
        filename: Original filename
        
    Returns:
        Normalized filename that is safe to use
    """
    if not filename:
        return "unnamed_file"
    
    # Split into name and extension
    path = Path(filename)
    name = path.stem
    ext = path.suffix
    
    # Normalize unicode characters (e.g., é -> e)
    name = unicodedata.normalize('NFKD', name)
    name = name.encode('ascii', 'ignore').decode('ascii')
    
    # Replace problematic characters with underscores
    # Keep: letters, numbers, hyphens, underscores, periods, spaces
    name = re.sub(r'[^\w\s\-\.]', '_', name)
    
    # Replace multiple spaces/underscores with single underscore
    name = re.sub(r'[\s_]+', '_', name)
    
    # Remove leading/trailing underscores and periods
    name = name.strip('_.')
    
    # Ensure name is not empty
    if not name:
        name = "unnamed"
    
    # Reconstruct filename
    return f"{name}{ext}"


def get_filename_from_path(file_path: str) -> str:
    """
    Extract filename from a file path.
    
    Args:
        file_path: File path (can be Windows or Unix style)
        
    Returns:
        Filename without path
    """
    # Handle both Windows and Unix paths
    return Path(file_path).name
