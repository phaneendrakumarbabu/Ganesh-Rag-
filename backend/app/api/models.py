import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import httpx
from app.config import settings

logger = logging.getLogger("rag_assistant.models")

router = APIRouter(prefix="/models", tags=["Model Management"])

CONFIGS_PATH = Path("data/model_configs.json")
TAG_REGEX = re.compile(r"^[a-zA-Z0-9_.-]+(:[a-zA-Z0-9_.-]+)?$")


def _load_model_configs() -> Dict[str, Any]:
    CONFIGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    if CONFIGS_PATH.exists():
        try:
            with open(CONFIGS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Error loading model configs: {e}")
    return {}


def _save_model_configs(configs: Dict[str, Any]) -> None:
    CONFIGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIGS_PATH, "w", encoding="utf-8") as f:
        json.dump(configs, f, indent=2)


class SwitchModelRequest(BaseModel):
    model: str


class PullModelRequest(BaseModel):
    model: str


class ContextConfigRequest(BaseModel):
    model: str
    num_ctx: int = Field(default=4096, ge=2048, le=32768)


class OllamaModelInfo(BaseModel):
    name: str
    model: str
    size: Optional[int] = None
    parameter_size: Optional[str] = None
    family: Optional[str] = None
    quantization: Optional[str] = None
    modified_at: Optional[str] = None


class OllamaStatusResponse(BaseModel):
    is_online: bool
    active_model: str
    provider: str
    base_url: str
    models: List[OllamaModelInfo]
    context_config: Dict[str, Any] = Field(default_factory=dict)


@router.get("/ollama", response_model=OllamaStatusResponse)
async def get_ollama_models() -> OllamaStatusResponse:
    """Retrieve installed Ollama models from the local daemon."""
    base_url = "http://localhost:11434"
    models: List[OllamaModelInfo] = []
    is_online = False

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            res = await client.get(f"{base_url}/api/tags")
            if res.status_code == 200:
                is_online = True
                data = res.json()
                raw_models = data.get("models", [])
                for rm in raw_models:
                    details = rm.get("details", {})
                    models.append(
                        OllamaModelInfo(
                            name=rm.get("name", ""),
                            model=rm.get("model", rm.get("name", "")),
                            size=rm.get("size"),
                            parameter_size=details.get("parameter_size"),
                            family=details.get("family"),
                            quantization=details.get("quantization_level"),
                            modified_at=rm.get("modified_at"),
                        )
                    )
    except Exception as e:
        logger.warning(f"Could not connect to Ollama daemon at {base_url}: {e}")

    # Fallback default if daemon reported no models or was unreachable
    if not models and settings.LLM_MODEL:
        models.append(
            OllamaModelInfo(
                name=settings.LLM_MODEL,
                model=settings.LLM_MODEL,
                parameter_size="Active",
            )
        )

    all_configs = _load_model_configs()
    active_cfg = all_configs.get(settings.LLM_MODEL, {"num_ctx": 4096})

    return OllamaStatusResponse(
        is_online=is_online,
        active_model=settings.LLM_MODEL,
        provider=settings.LLM_PROVIDER,
        base_url=settings.LLM_BASE_URL,
        models=models,
        context_config=active_cfg,
    )


@router.post("/ollama/switch")
async def switch_ollama_model(req: SwitchModelRequest) -> Dict[str, Any]:
    """Switch active generation model at runtime."""
    new_model = req.model.strip()
    if not new_model:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Model name cannot be empty.",
        )

    old_model = settings.LLM_MODEL
    settings.LLM_MODEL = new_model

    # Reset shared coordinator so next query rebuilds LLM with new model
    import app.api.query as query_module
    query_module._shared_coordinator = None

    logger.info(f"Switched active LLM model from '{old_model}' to '{new_model}'")

    return {
        "status": "success",
        "previous_model": old_model,
        "active_model": new_model,
        "message": f"Active LLM switched to '{new_model}'.",
    }


@router.post("/pull")
async def pull_model_stream(req: PullModelRequest):
    """
    Stream Ollama /api/pull NDJSON as Server-Sent Events (SSE).
    Validates model tag and reports progress, speed, and ETA.
    """
    model_tag = req.model.strip()
    if not model_tag or not TAG_REGEX.match(model_tag):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid model tag '{model_tag}'. Must be format 'name' or 'name:tag'.",
        )

    base_url = "http://localhost:11434"

    async def generate_events():
        client_timeout = httpx.Timeout(1800.0, connect=5.0)
        try:
            async with httpx.AsyncClient(timeout=client_timeout) as client:
                async with client.stream(
                    "POST",
                    f"{base_url}/api/pull",
                    json={"model": model_tag, "stream": True},
                ) as resp:
                    if resp.status_code != 200:
                        err_text = await resp.aread()
                        yield f"event: error\ndata: {json.dumps({'error': err_text.decode('utf-8', 'ignore')})}\n\n"
                        return

                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        yield f"event: progress\ndata: {line}\n\n"

                    yield f"event: done\ndata: {json.dumps({'status': 'success', 'model': model_tag})}\n\n"
        except httpx.ConnectError:
            yield f"event: error\ndata: {json.dumps({'error': 'Ollama daemon is offline at http://localhost:11434. Please start it with `ollama serve`.'})}\n\n"
        except Exception as e:
            logger.error(f"Error streaming pull for {model_tag}: {e}")
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/{model_name:path}")
async def delete_ollama_model(model_name: str) -> Dict[str, Any]:
    """Delete an installed model from local Ollama daemon."""
    clean_name = model_name.strip()
    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Model name is required.",
        )

    base_url = "http://localhost:11434"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.request(
                "DELETE",
                f"{base_url}/api/delete",
                json={"model": clean_name},
            )
            if resp.status_code not in (200, 204):
                err_text = resp.text
                raise HTTPException(
                    status_code=resp.status_code,
                    detail=f"Failed to delete model: {err_text}",
                )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ollama daemon unreachable at http://localhost:11434",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error deleting model: {str(e)}",
        )

    return {"status": "success", "message": f"Model '{clean_name}' successfully removed."}


@router.get("/context")
async def get_context_configs() -> Dict[str, Any]:
    """Get saved num_ctx configs per model."""
    configs = _load_model_configs()
    active_model = settings.LLM_MODEL
    current = configs.get(active_model, {"num_ctx": 4096})
    return {
        "active_model": active_model,
        "current_num_ctx": current.get("num_ctx", 4096),
        "configs": configs,
    }


@router.post("/context")
async def set_context_config(req: ContextConfigRequest) -> Dict[str, Any]:
    """Set num_ctx context window size for a specific model."""
    configs = _load_model_configs()
    configs[req.model] = {"num_ctx": req.num_ctx}
    _save_model_configs(configs)

    # If this is active model, update shared coordinator
    if req.model == settings.LLM_MODEL:
        import app.api.query as query_module
        query_module._shared_coordinator = None

    return {
        "status": "success",
        "model": req.model,
        "num_ctx": req.num_ctx,
        "message": f"Context window for '{req.model}' set to {req.num_ctx} tokens.",
    }
