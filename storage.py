"""
Local file system storage for RumeLiLM
"""
from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

print(f"[Storage] Local file system storage initialized")

# Local storage directory
STORAGE_DIR = Path(__file__).parent / "data"
UPLOADS_DIR = STORAGE_DIR / "uploads"
VERSIONS_DIR = STORAGE_DIR / "versions"

# Create directories if they don't exist
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
VERSIONS_DIR.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class FileRef:
    file_id: str
    path: str  # Local file path


def new_file_id() -> str:
    """Generate unique file ID"""
    return uuid.uuid4().hex


def save_upload(user_id: str, contents: bytes, ext: str, filename: Optional[str] = None) -> FileRef:
    """
    Save file to local storage: data/uploads/{file_id}{ext}
    
    Args:
        user_id: User ID (not used in local mode, kept for compatibility)
        contents: File bytes
        ext: File extension (.xlsx or .csv)
        filename: Original filename (for metadata)
    
    Returns:
        FileRef with file_id and local path
    """
    if ext not in (".xlsx", ".csv"):
        raise ValueError("ext must be .xlsx or .csv")
    
    file_id = new_file_id()
    file_path = UPLOADS_DIR / f"{file_id}{ext}"
    
    try:
        # Write file to disk
        file_path.write_bytes(contents)
        
        # Save metadata if filename provided
        if filename:
            metadata_path = UPLOADS_DIR / f"{file_id}.meta"
            metadata_path.write_text(filename)
        
        print(f"[Storage] Local save success: {file_path}")
        return FileRef(file_id=file_id, path=str(file_path))
    
    except Exception as e:
        print(f"[Storage] Local save failed: {file_path}, error: {e}")
        raise RuntimeError(f"Failed to save file locally: {e}")


def load_upload(user_id: str, file_id: str, ext: str) -> bytes:
    """
    Load uploaded file from local storage
    
    Args:
        user_id: User ID (not used in local mode, kept for compatibility)
        file_id: File ID
        ext: File extension (.xlsx or .csv)
    
    Returns:
        File bytes
    """
    file_path = UPLOADS_DIR / f"{file_id}{ext}"
    
    try:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        print(f"[Storage] Local load success: {file_path}")
        return file_path.read_bytes()
    
    except Exception as e:
        print(f"[Storage] Local load failed: {file_path}, error: {e}")
        raise FileNotFoundError(f"File not found locally: {file_path}")


def save_version(user_id: str, file_id: str, df_bytes: bytes, version_no: int) -> str:
    """
    Save DataFrame version locally: data/versions/{file_id}/v{version_no}.pkl
    
    Args:
        user_id: User ID (not used in local mode, kept for compatibility)
        file_id: File ID
        df_bytes: Pickled DataFrame bytes
        version_no: Version number
    
    Returns:
        Local file path
    """
    version_dir = VERSIONS_DIR / file_id
    version_dir.mkdir(parents=True, exist_ok=True)
    
    version_path = version_dir / f"v{version_no}.pkl"
    
    try:
        version_path.write_bytes(df_bytes)
        print(f"[Storage] Local save version success: {version_path}")
        return str(version_path)
    
    except Exception as e:
        print(f"[Storage] Local save version failed: {version_path}, error: {e}")
        raise RuntimeError(f"Failed to save version locally: {e}")


def load_version(user_id: str, file_id: str, version_no: int) -> bytes:
    """
    Load DataFrame version from local storage
    
    Args:
        user_id: User ID (not used in local mode, kept for compatibility)
        file_id: File ID
        version_no: Version number
    
    Returns:
        Pickled DataFrame bytes
    """
    version_path = VERSIONS_DIR / file_id / f"v{version_no}.pkl"
    
    try:
        if not version_path.exists():
            raise FileNotFoundError(f"Version not found: {version_path}")
        
        print(f"[Storage] Local load version success: {version_path}")
        return version_path.read_bytes()
    
    except Exception as e:
        print(f"[Storage] Local load version failed: {version_path}, error: {e}")
        raise FileNotFoundError(f"Version not found locally: {version_path}")


def find_upload_ext(user_id: str, file_id: str) -> str:
    """
    Find the extension of an uploaded file (.xlsx or .csv)
    
    Args:
        user_id: User ID (not used in local mode, kept for compatibility)
        file_id: File ID
    
    Returns:
        Extension (.xlsx or .csv)
    """
    for ext in (".xlsx", ".csv"):
        file_path = UPLOADS_DIR / f"{file_id}{ext}"
        if file_path.exists():
            return ext
    
    raise FileNotFoundError(f"Upload not found for file_id={file_id}")


def delete_file(user_id: str, file_id: str) -> None:
    """
    Delete all files associated with a file_id (upload + all versions)
    
    Args:
        user_id: User ID (not used in local mode, kept for compatibility)
        file_id: File ID
    """
    import shutil
    
    try:
        # Delete upload files
        for ext in (".xlsx", ".csv"):
            file_path = UPLOADS_DIR / f"{file_id}{ext}"
            if file_path.exists():
                file_path.unlink()
                print(f"[Storage] Deleted: {file_path}")
        
        # Delete metadata
        metadata_path = UPLOADS_DIR / f"{file_id}.meta"
        if metadata_path.exists():
            metadata_path.unlink()
        
        # Delete all versions
        version_dir = VERSIONS_DIR / file_id
        if version_dir.exists():
            shutil.rmtree(version_dir)
            print(f"[Storage] Deleted version directory: {version_dir}")
    
    except Exception as e:
        print(f"[Storage] Delete failed for file_id={file_id}, error: {e}")

