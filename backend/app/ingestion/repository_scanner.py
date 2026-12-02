import os
import zipfile
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Generator, List, Optional, Set, Tuple
from app.config import settings


IGNORED_DIRECTORIES: Set[str] = {
    ".git",
    ".github",
    ".gitlab",
    ".vscode",
    ".idea",
    "node_modules",
    "dist",
    "build",
    "out",
    "target",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "env",
    ".tox",
    ".eggs",
}

IGNORED_FILES: Set[str] = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "Pipfile.lock",
    "composer.lock",
    "Cargo.lock",
    ".DS_Store",
    "Thumbs.db",
}

BINARY_EXTENSIONS: Set[str] = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg",
    ".pdf", ".exe", ".dll", ".so", ".dylib", ".bin",
    ".tar", ".gz", ".zip", ".7z", ".rar",
    ".pyc", ".pyo", ".class", ".wasm",
    ".woff", ".woff2", ".ttf", ".eot",
    ".mp3", ".mp4", ".wav", ".avi", ".mov",
}

EXTENSION_TO_LANGUAGE: Dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "jsx",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".md": "markdown",
    ".markdown": "markdown",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
}


class SecurityError(Exception):
    """Raised when an archive violates safety parameters."""
    pass


class RepositoryScanner:
    def __init__(
        self,
        max_upload_size_mb: int = settings.MAX_UPLOAD_SIZE_MB,
        max_archive_files: int = settings.MAX_ARCHIVE_FILES,
        max_archive_ratio: int = settings.MAX_ARCHIVE_RATIO,
    ):
        self.max_bytes = max_upload_size_mb * 1024 * 1024
        self.max_files = max_archive_files
        self.max_ratio = max_archive_ratio

    def safe_extract_zip(self, zip_path: Path) -> Path:
        """Extract a zip archive safely, rejecting traversal, symlinks, and zip bombs."""
        temp_dir = Path(tempfile.mkdtemp(prefix="repo_extract_"))

        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                infolist = zf.infolist()
                
                # Check file count
                if len(infolist) > self.max_files:
                    raise SecurityError(
                        f"Archive exceeds maximum file count limit ({len(infolist)} > {self.max_files})"
                    )

                total_uncompressed = 0
                compressed_size = zip_path.stat().st_size or 1

                for info in infolist:
                    filename = info.filename
                    
                    # Traversal check: check for .. or absolute paths
                    if ".." in filename.split("/") or ".." in filename.split("\\"):
                        raise SecurityError(f"Directory traversal detected in archive path: {filename}")
                    if os.path.isabs(filename) or filename.startswith("/") or filename.startswith("\\"):
                        raise SecurityError(f"Absolute path detected in archive path: {filename}")
                    
                    # Symlink check (Unix mode 0o120000 = S_IFLNK)
                    if (info.external_attr >> 16) & 0o170000 == 0o120000:
                        raise SecurityError(f"Symlinks are disallowed for security reasons: {filename}")

                    total_uncompressed += info.file_size
                    if total_uncompressed > self.max_bytes:
                        raise SecurityError(
                            f"Archive exceeds uncompressed size limit ({total_uncompressed} > {self.max_bytes} bytes)"
                        )

                # Compression ratio check (zip bomb defense)
                ratio = total_uncompressed / compressed_size
                if ratio > self.max_ratio:
                    raise SecurityError(
                        f"Archive compression ratio suspicious ({ratio:.1f} > {self.max_ratio})"
                    )

                # Perform actual extraction
                for info in infolist:
                    # Resolve destination path safely
                    dest = (temp_dir / info.filename).resolve()
                    if not str(dest).startswith(str(temp_dir.resolve())):
                        raise SecurityError(f"Path traversal detected during extraction: {info.filename}")

                    zf.extract(info, temp_dir)

            return temp_dir

        except Exception:
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise

    def scan_directory(
        self, root_dir: Path
    ) -> Generator[Tuple[Path, str, str], None, None]:
        """
        Walk extracted directory, yield (relative_path, language, content).
        Skips binaries, vendor dirs, and lockfiles.
        """
        root_path = root_dir.resolve()

        for current_root, dirs, files in os.walk(root_path):
            # Prune ignored directories in-place
            dirs[:] = [d for d in dirs if d not in IGNORED_DIRECTORIES]

            for file in files:
                if file in IGNORED_FILES:
                    continue

                full_path = Path(current_root) / file
                ext = full_path.suffix.lower()

                if ext in BINARY_EXTENSIONS:
                    continue

                language = EXTENSION_TO_LANGUAGE.get(ext)
                if not language:
                    # If extension not explicitly recognized, skip unknown binaries
                    continue

                rel_path = full_path.relative_to(root_path)

                try:
                    # Read as UTF-8 text with strict error handling, skip non-decodable
                    content = full_path.read_text(encoding="utf-8")
                    yield rel_path, language, content
                except (UnicodeDecodeError, PermissionError):
                    continue
