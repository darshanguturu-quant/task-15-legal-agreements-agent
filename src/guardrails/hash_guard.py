"""Cryptographic integrity guard for tamper detection and document fingerprinting."""

import hashlib
from pathlib import Path
from typing import Union


class TamperDetectedError(Exception):
    """Raised when document content does not match recorded cryptographic hash."""
    pass


class HashGuard:
    """Computes and validates SHA-256 document checksums."""

    @staticmethod
    def compute_sha256(content: Union[str, bytes]) -> str:
        """Compute SHA-256 hash of text or bytes."""
        if isinstance(content, str):
            # Normalize CRLF to LF for deterministic cross-platform hashing
            normalized = content.replace("\r\n", "\n").encode("utf-8")
        else:
            normalized = content
        return hashlib.sha256(normalized).hexdigest()

    @staticmethod
    def compute_file_sha256(file_path: Path) -> str:
        """Compute SHA-256 hash of a file on disk."""
        content = Path(file_path).read_text(encoding="utf-8", errors="ignore")
        return HashGuard.compute_sha256(content)

    @classmethod
    def verify_integrity(cls, current_content: str, expected_hash: str) -> bool:
        """Verify that current_content matches expected_hash.
        
        Raises TamperDetectedError if mismatch occurs.
        """
        current_hash = cls.compute_sha256(current_content)
        if current_hash != expected_hash:
            raise TamperDetectedError(
                f"Document integrity compromised! Current SHA-256 ({current_hash}) "
                f"does not match expected fingerprint ({expected_hash})."
            )
        return True
