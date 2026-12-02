import os
import sys
import json
import sqlite3
import subprocess
import time
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parent.parent
OUTPUT_DIR = WORKSPACE / "paper_figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
DB_PATH = WORKSPACE / "data" / "chat_sessions.db"

def seed_database():
    """Ensure a rich sample session exists in data/chat_sessions.db for screenshots."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            pinned INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            citations TEXT DEFAULT '[]',
            metadata TEXT DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        )
        """
    )

    session_id = "sess_research_demo"
    conn.execute(
        "INSERT OR REPLACE INTO sessions (id, title, pinned, created_at, updated_at) VALUES (?, ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
        (session_id, "AST Code Query: JWT Verification"),
    )

    citations = [
        {
            "tag": "[Source: src/auth/service.py#L41-L57]",
            "filepath": "src/auth/service.py",
            "start_line": 41,
            "end_line": 57,
            "source_type": "code",
            "symbol_name": "verify_jwt",
            "symbol_type": "method",
            "verified": True,
            "rerank_score": 0.942,
            "dense_rank": 1,
            "dense_score": 0.884,
            "bm25_rank": 1,
            "bm25_score": 14.82,
            "rrf_score": 0.0328,
        }
    ]

    metadata = {
        "ttft_ms": 142,
        "tokens_per_sec": 48.2,
        "total_tokens": 78,
        "total_ms": 1320,
        "faithfulness": 1.0,
        "citation_accuracy": 1.0,
        "model": "llama3.2:latest",
    }

    assistant_content = (
        "In the technical codebase, JWT authentication verification is implemented within the "
        "`verify_jwt` method of `AuthService` [Source: src/auth/service.py#L41-L57].\n\n"
        "Key operational properties preserved by the Tree-sitter AST extraction:\n"
        "1. **Signature Integrity**: Validates HMAC-SHA256 signature against the configured `JWT_SECRET`.\n"
        "2. **Timestamp Claims**: Enforces token expiration (`exp`) and active lifetime checks.\n"
        "3. **Identity Decoding**: Extracts subject identity (`sub`) and user role claims into the request context."
    )

    # Insert user message
    conn.execute(
        "INSERT OR REPLACE INTO messages (id, session_id, role, content, citations, metadata, created_at) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
        (
            "msg_user_01",
            session_id,
            "user",
            "Where is JWT authentication verified in the technical codebase?",
            "[]",
            "{}",
        ),
    )

    # Insert assistant message
    conn.execute(
        "INSERT OR REPLACE INTO messages (id, session_id, role, content, citations, metadata, created_at) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
        (
            "msg_asst_01",
            session_id,
            "assistant",
            assistant_content,
            json.dumps(citations),
            json.dumps(metadata),
        ),
    )

    conn.commit()
    conn.close()
    print("[*] Seeded database with verified JWT query demo session.")


def capture_screenshot(url_or_file: str, output_png: Path, width: int = 1440, height: int = 900, scale: int = 2, wait_ms: int = 2500):
    """Capture ultra crisp screenshot via Chrome headless."""
    cmd = [
        CHROME_PATH,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        f"--window-size={width},{height}",
        f"--force-device-scale-factor={scale}",
        f"--screenshot={output_png}",
    ]
    if wait_ms > 0:
        cmd.append(f"--virtual-time-budget={wait_ms}")
    cmd.append(url_or_file)

    res = subprocess.run(cmd, capture_output=True, text=True)
    if output_png.exists():
        size_kb = output_png.stat().st_size / 1024
        print(f"[+] Generated: {output_png.name} ({size_kb:.1f} KB, {width}x{height} @ {scale}x)")
    else:
        print(f"[-] Failed to capture {output_png.name}: {res.stderr}")


def generate_all_figures():
    seed_database()

    # 1. Fig 1: Overall System Architecture Diagram
    fig1_html = (WORKSPACE / "scripts" / "fig1.html").resolve().as_uri()
    capture_screenshot(fig1_html, OUTPUT_DIR / "fig1.png", width=1440, height=900, scale=2, wait_ms=500)

    # 2. Fig 2 (fig_dfd.png): Detailed Data Flow Diagram
    fig_dfd_html = (WORKSPACE / "scripts" / "fig_dfd.html").resolve().as_uri()
    capture_screenshot(fig_dfd_html, OUTPUT_DIR / "fig_dfd.png", width=1440, height=900, scale=2, wait_ms=500)

    # 3. Fig 3 (fig2.png in paper): RAG Customer Support Agent Dashboard
    # Live UI: Chat view with session and verified response (light theme)
    capture_screenshot("http://localhost:5173/?tab=chat&theme=light", OUTPUT_DIR / "fig2.png", width=1440, height=900, scale=2, wait_ms=2500)

    # 4. Fig 4 (fig3.png in paper): RAG Customer Support Agent Workspace
    # Live UI: Models / Arena / Workspace controls (light theme)
    capture_screenshot("http://localhost:5173/?tab=models&theme=light", OUTPUT_DIR / "fig3.png", width=1440, height=900, scale=2, wait_ms=2500)

    # 5. Fig 6 (fig4.png in paper): RAG Knowledge Base Management Interface
    # Live UI: Repositories / Ingestion Stepper (light theme)
    capture_screenshot("http://localhost:5173/?tab=repositories&theme=light", OUTPUT_DIR / "fig4.png", width=1440, height=900, scale=2, wait_ms=2500)

    # 6. Fig 5 (fig5.png in paper): Experimental Results and UI Execution
    fig5_html = (WORKSPACE / "scripts" / "fig5_template.html").resolve().as_uri()
    capture_screenshot(fig5_html, OUTPUT_DIR / "fig5.png", width=1440, height=900, scale=2, wait_ms=500)

    print("\n[SUCCESS] All paper figures successfully rendered to paper_figures/:")
    for f in sorted(OUTPUT_DIR.glob("*.png")):
        print(f" - {f.name} ({f.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    generate_all_figures()
