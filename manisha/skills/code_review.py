"""Code review skill — reads files and prepares context for Claude."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java",
    ".cpp", ".c", ".h", ".cs", ".rb", ".php", ".swift", ".kt",
    ".yaml", ".yml", ".json", ".toml", ".sh", ".sql", ".html", ".css",
}

MAX_FILE_CHARS = 30_000  # ~8k tokens, safe for Claude


def read_file_for_review(path: str) -> dict:
    """Read a file and return structured content for the AI."""
    p = Path(path).expanduser().resolve()

    if not p.exists():
        return {"error": f"File not found: {path}"}

    if p.suffix not in SUPPORTED_EXTENSIONS:
        return {"error": f"Unsupported file type: {p.suffix}"}

    try:
        content = p.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return {"error": str(e)}

    if len(content) > MAX_FILE_CHARS:
        content = content[:MAX_FILE_CHARS] + "\n\n... [truncated — file too large]"

    return {
        "path": str(p),
        "language": _detect_language(p.suffix),
        "lines": content.count("\n") + 1,
        "content": content,
    }


def get_git_diff(repo_path: str = ".") -> Optional[str]:
    """Get staged or unstaged git diff for review."""
    try:
        result = subprocess.run(
            ["git", "diff", "HEAD"],
            capture_output=True, text=True, cwd=repo_path, timeout=10
        )
        diff = result.stdout.strip()
        if not diff:
            result = subprocess.run(
                ["git", "diff"],
                capture_output=True, text=True, cwd=repo_path, timeout=10
            )
            diff = result.stdout.strip()
        return diff if diff else None
    except (subprocess.SubprocessError, FileNotFoundError):
        return None


def _detect_language(suffix: str) -> str:
    mapping = {
        ".py": "python", ".js": "javascript", ".ts": "typescript",
        ".tsx": "tsx", ".jsx": "jsx", ".go": "go", ".rs": "rust",
        ".java": "java", ".cpp": "c++", ".c": "c", ".cs": "c#",
        ".rb": "ruby", ".php": "php", ".swift": "swift", ".kt": "kotlin",
        ".yaml": "yaml", ".yml": "yaml", ".json": "json", ".toml": "toml",
        ".sh": "bash", ".sql": "sql", ".html": "html", ".css": "css",
    }
    return mapping.get(suffix, "text")
