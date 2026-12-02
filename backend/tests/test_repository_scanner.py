import zipfile
import io
from pathlib import Path
import pytest
from app.ingestion.repository_scanner import RepositoryScanner, SecurityError


def test_safe_extract_valid_zip(tmp_path: Path):
    zip_path = tmp_path / "valid.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("src/main.py", "def main(): pass")
        zf.writestr("README.md", "# Valid Repository")

    scanner = RepositoryScanner()
    extracted_dir = scanner.safe_extract_zip(zip_path)
    try:
        assert (extracted_dir / "src/main.py").exists()
        assert (extracted_dir / "README.md").exists()
    finally:
        import shutil
        shutil.rmtree(extracted_dir, ignore_errors=True)


def test_reject_directory_traversal(tmp_path: Path):
    zip_path = tmp_path / "traversal.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("../evil.py", "malicious_code = True")

    scanner = RepositoryScanner()
    with pytest.raises(SecurityError, match="traversal"):
        scanner.safe_extract_zip(zip_path)


def test_reject_absolute_path(tmp_path: Path):
    zip_path = tmp_path / "absolute.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("/root/evil.py", "malicious_code = True")

    scanner = RepositoryScanner()
    with pytest.raises(SecurityError, match="Absolute path"):
        scanner.safe_extract_zip(zip_path)


def test_reject_zip_bomb_file_count(tmp_path: Path):
    zip_path = tmp_path / "bomb_count.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for i in range(15):
            zf.writestr(f"file_{i}.txt", f"data {i}")

    # Set scanner limit to 10 files
    scanner = RepositoryScanner(max_archive_files=10)
    with pytest.raises(SecurityError, match="file count limit"):
        scanner.safe_extract_zip(zip_path)


def test_scanner_ignores_binaries_and_lockfiles(tmp_path: Path):
    # Setup test directory tree
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    (repo_dir / "src").mkdir()
    (repo_dir / "node_modules").mkdir()
    (repo_dir / ".git").mkdir()

    (repo_dir / "src/auth.py").write_text("def auth(): pass", encoding="utf-8")
    (repo_dir / "node_modules/pkg.js").write_text("console.log()", encoding="utf-8")
    (repo_dir / ".git/config").write_text("git config", encoding="utf-8")
    (repo_dir / "package-lock.json").write_text("{}", encoding="utf-8")
    (repo_dir / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00")

    scanner = RepositoryScanner()
    scanned = list(scanner.scan_directory(repo_dir))
    scanned_paths = [str(p[0]).replace("\\", "/") for p in scanned]

    assert "src/auth.py" in scanned_paths
    assert not any("node_modules" in p for p in scanned_paths)
    assert not any(".git" in p for p in scanned_paths)
    assert not any("package-lock.json" in p for p in scanned_paths)
    assert not any("logo.png" in p for p in scanned_paths)
