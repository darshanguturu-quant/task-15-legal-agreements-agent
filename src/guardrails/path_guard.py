"""Path traversal guard to ensure safe filesystem isolation."""

from pathlib import Path


class PathGuard:
    """Restricts contract reads and writes to authorized sandbox roots."""

    def __init__(self, allowed_root: Path):
        self.allowed_root = Path(allowed_root).resolve()

    def validate_safe_path(self, target_path: Path) -> Path:
        """Validate that target_path is strictly within allowed_root.
        
        Raises PermissionError if path traversal is detected.
        """
        resolved = Path(target_path).resolve()
        try:
            resolved.relative_to(self.allowed_root)
        except ValueError:
            raise PermissionError(
                f"Path traversal detected: '{target_path}' is outside sandbox root '{self.allowed_root}'"
            )
        return resolved

    def is_safe(self, target_path: Path) -> bool:
        """Return True if path is safely inside allowed root, False otherwise."""
        try:
            self.validate_safe_path(target_path)
            return True
        except PermissionError:
            return False
