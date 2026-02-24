"""Object storage abstraction layer."""
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import BinaryIO, Optional

from app.core.config import settings

try:
    from minio import Minio
    from minio.error import S3Error
    MINIO_AVAILABLE = True
except ImportError:
    MINIO_AVAILABLE = False


class StorageBackend(ABC):
    """Abstract base class for storage backends."""
    
    @abstractmethod
    def save_file(self, file_path: str, file_obj: BinaryIO) -> str:
        """Save a file and return its storage path."""
        pass
    
    @abstractmethod
    def save_file_streaming(self, file_path: str, file_obj: BinaryIO, chunk_size: int = 8192) -> str:
        """Save a file using streaming approach and return its storage path."""
        pass
    
    @abstractmethod
    def get_file(self, file_path: str) -> BinaryIO:
        """Retrieve a file."""
        pass
    
    @abstractmethod
    def delete_file(self, file_path: str) -> bool:
        """Delete a file."""
        pass
    
    @abstractmethod
    def exists(self, file_path: str) -> bool:
        """Check if a file exists."""
        pass


class LocalStorageBackend(StorageBackend):
    """Local filesystem storage backend."""
    
    def __init__(self, base_path: str = None):
        self.base_path = Path(base_path or settings.LOCAL_STORAGE_PATH)
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def save_file(self, file_path: str, file_obj: BinaryIO) -> str:
        """Save a file to local filesystem."""
        full_path = self.base_path / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(full_path, 'wb') as f:
            f.write(file_obj.read())
        
        file_obj.seek(0)  # Reset file pointer
        return file_path
    
    def save_file_streaming(self, file_path: str, file_obj: BinaryIO, chunk_size: int = 8192) -> str:
        """Save a file to local filesystem using streaming approach."""
        full_path = self.base_path / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(full_path, 'wb') as f:
            while True:
                chunk = file_obj.read(chunk_size)
                if not chunk:
                    break
                f.write(chunk)
        
        file_obj.seek(0)  # Reset file pointer
        return file_path
    
    def get_file(self, file_path: str) -> BinaryIO:
        """Retrieve a file from local filesystem."""
        full_path = self.base_path / file_path
        if not full_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        return open(full_path, 'rb')
    
    def delete_file(self, file_path: str) -> bool:
        """Delete a file from local filesystem."""
        full_path = self.base_path / file_path
        if full_path.exists():
            full_path.unlink()
            return True
        return False
    
    def exists(self, file_path: str) -> bool:
        """Check if a file exists in local filesystem."""
        full_path = self.base_path / file_path
        return full_path.exists()


class MinIOStorageBackend(StorageBackend):
    """MinIO (S3-compatible) storage backend."""
    
    def __init__(self):
        if not MINIO_AVAILABLE:
            raise ImportError("MinIO not available. Install minio package.")
        
        self.client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
        )
        self.bucket_name = settings.MINIO_BUCKET_NAME
        self._ensure_bucket()
    
    def _ensure_bucket(self):
        """Ensure bucket exists."""
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
        except S3Error as e:
            raise RuntimeError(f"Failed to create bucket: {e}")
    
    def save_file(self, file_path: str, file_obj: BinaryIO) -> str:
        """Save a file to MinIO."""
        try:
            file_obj.seek(0)
            file_size = len(file_obj.read())
            file_obj.seek(0)
            
            self.client.put_object(
                self.bucket_name,
                file_path,
                file_obj,
                length=file_size,
            )
            return file_path
        except S3Error as e:
            raise RuntimeError(f"Failed to save file to MinIO: {e}")
    
    def save_file_streaming(self, file_path: str, file_obj: BinaryIO, chunk_size: int = 8192) -> str:
        """Save a file to MinIO using streaming approach."""
        try:
            # For MinIO, we can use the existing put_object with streaming support
            # The client already handles streaming, so this is essentially the same
            file_obj.seek(0)
            
            # Get file size for streaming
            file_obj.seek(0, 2)  # Seek to end
            file_size = file_obj.tell()
            file_obj.seek(0)  # Reset to beginning
            
            self.client.put_object(
                self.bucket_name,
                file_path,
                file_obj,
                length=file_size,
            )
            return file_path
        except S3Error as e:
            raise RuntimeError(f"Failed to save file to MinIO: {e}")
    
    def get_file(self, file_path: str) -> BinaryIO:
        """Retrieve a file from MinIO."""
        try:
            from io import BytesIO
            response = self.client.get_object(self.bucket_name, file_path)
            data = response.read()
            response.close()
            response.release_conn()
            return BytesIO(data)
        except S3Error as e:
            raise FileNotFoundError(f"File not found in MinIO: {e}")
    
    def delete_file(self, file_path: str) -> bool:
        """Delete a file from MinIO."""
        try:
            self.client.remove_object(self.bucket_name, file_path)
            return True
        except S3Error:
            return False
    
    def exists(self, file_path: str) -> bool:
        """Check if a file exists in MinIO."""
        try:
            self.client.stat_object(self.bucket_name, file_path)
            return True
        except S3Error:
            return False


def get_storage_backend() -> StorageBackend:
    """Get the configured storage backend."""
    if settings.USE_LOCAL_STORAGE:
        return LocalStorageBackend()
    elif MINIO_AVAILABLE:
        try:
            return MinIOStorageBackend()
        except Exception as e:
            # Fallback to local storage if MinIO fails
            print(f"Warning: MinIO unavailable, falling back to local storage: {e}")
            return LocalStorageBackend()
    else:
        return LocalStorageBackend()
