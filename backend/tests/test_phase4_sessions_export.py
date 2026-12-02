import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db.sessions import SessionStore

client = TestClient(app)


def test_sessions_crud_and_messages(tmp_path):
    # Direct store test with tmp db
    db_file = tmp_path / "test_sessions.db"
    store = SessionStore(db_path=db_file)

    s1 = store.create_session("Neural Networks Discussion")
    assert s1.id.startswith("sess_")
    assert s1.title == "Neural Networks Discussion"
    assert not s1.pinned

    # Add messages
    m1 = store.add_message(s1.id, "user", "What is gradient descent?")
    assert m1.content == "What is gradient descent?"
    assert m1.role == "user"

    m2 = store.add_message(
        s1.id,
        "assistant",
        "Gradient descent optimizes loss [Source: deep_learning.pdf#Page=45]",
        citations=[{"tag": "[Source: deep_learning.pdf#Page=45]"}],
    )
    assert len(m2.citations) == 1

    messages = store.get_session_messages(s1.id)
    assert len(messages) == 2

    # Pin & rename
    s1_updated = store.update_session(s1.id, title="Deep Learning Foundations", pinned=True)
    assert s1_updated.title == "Deep Learning Foundations"
    assert s1_updated.pinned is True

    # List
    all_sess = store.list_sessions()
    assert len(all_sess) == 1
    assert all_sess[0].message_count == 2

    # Delete
    deleted = store.delete_session(s1.id)
    assert deleted is True
    assert len(store.list_sessions()) == 0


def test_sessions_api_endpoints():
    # 1. Create session via API
    res = client.post("/api/sessions", json={"title": "API Session Test"})
    assert res.status_code == 200
    data = res.json()
    sess_id = data["id"]
    assert data["title"] == "API Session Test"

    # 2. Add message
    res = client.post(
        f"/api/sessions/{sess_id}/messages",
        json={
            "role": "user",
            "content": "Where is token verification?",
        },
    )
    assert res.status_code == 200

    res = client.post(
        f"/api/sessions/{sess_id}/messages",
        json={
            "role": "assistant",
            "content": "Token verification is located in [Source: src/auth/service.py#L20-L40]",
            "citations": [{"tag": "[Source: src/auth/service.py#L20-L40]"}],
        },
    )
    assert res.status_code == 200

    # 3. Export Markdown
    res_md = client.get(f"/api/sessions/{sess_id}/export?format=markdown")
    assert res_md.status_code == 200
    assert "# API Session Test" in res_md.text
    assert "References & Citations" in res_md.text
    assert "src/auth/service.py" in res_md.text

    # 4. Export LaTeX
    res_tex = client.get(f"/api/sessions/{sess_id}/export?format=latex")
    assert res_tex.status_code == 200
    assert r"\documentclass{article}" in res_tex.text
    assert r"\footnote{Source: src/auth/service.py\#L20-L40}" in res_tex.text

    # 5. Delete session
    res_del = client.delete(f"/api/sessions/{sess_id}")
    assert res_del.status_code == 200
