import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_models_pull_validation():
    # Invalid model tag should return 400
    res = client.post("/api/models/pull", json={"model": "invalid$$model#name"})
    assert res.status_code == 400
    assert "Invalid model tag" in res.json().get("detail", "")


def test_context_window_config():
    # Get context configs
    get_res = client.get("/api/models/context")
    assert get_res.status_code == 200
    assert "active_model" in get_res.json()

    # Set context window (within 2048-32768)
    set_res = client.post(
        "/api/models/context",
        json={"model": "llama3.2", "num_ctx": 8192},
    )
    assert set_res.status_code == 200
    assert set_res.json()["num_ctx"] == 8192

    # Out of range should fail validation (ge 2048, le 32768)
    invalid_res = client.post(
        "/api/models/context",
        json={"model": "llama3.2", "num_ctx": 1024},
    )
    assert invalid_res.status_code == 422


def test_prompt_templates_crud():
    # List templates (should include presets)
    res = client.get("/api/templates")
    assert res.status_code == 200
    templates = res.json()
    assert len(templates) >= 3
    preset_ids = [t["id"] for t in templates]
    assert "strict-code-architect" in preset_ids

    # Duplicate preset
    dup_res = client.post("/api/templates/strict-code-architect/duplicate")
    assert dup_res.status_code == 200
    dup_data = dup_res.json()
    assert dup_data["is_preset"] is False
    assert "(Copy)" in dup_data["name"]

    new_id = dup_data["id"]

    # Update duplicated template
    up_res = client.put(
        f"/api/templates/{new_id}",
        json={"name": "Custom Modified Architect", "system_prompt": "Updated prompt."},
    )
    assert up_res.status_code == 200
    assert up_res.json()["name"] == "Custom Modified Architect"

    # Delete duplicated template
    del_res = client.delete(f"/api/templates/{new_id}")
    assert del_res.status_code == 200

    # Deleting preset should be blocked
    del_preset_res = client.delete("/api/templates/strict-code-architect")
    assert del_preset_res.status_code == 400


def test_arena_voting_and_stats():
    # Vote recording
    vote_res = client.post(
        "/api/query/arena/vote",
        json={
            "query": "How is authentication handled?",
            "model_a": "llama3.2",
            "model_b": "qwen2.5-coder:7b",
            "winner": "model_b",
            "comment": "Model B cited precise AST functions.",
        },
    )
    assert vote_res.status_code == 200
    assert vote_res.json()["status"] == "success"

    # Get stats
    stats_res = client.get("/api/query/arena/votes")
    assert stats_res.status_code == 200
    data = stats_res.json()
    assert "model_stats" in data
    assert "qwen2.5-coder:7b" in data["model_stats"]
