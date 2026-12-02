from typing import List
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from app.services.templates import PromptTemplate, template_service

router = APIRouter(prefix="/templates", tags=["Prompt Templates"])


class CreateTemplateRequest(BaseModel):
    name: str
    description: str
    system_prompt: str
    model_family: str = "generic"


class UpdateTemplateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    model_family: Optional[str] = None


from typing import Optional


@router.get("", response_model=List[PromptTemplate])
async def list_templates() -> List[PromptTemplate]:
    """Retrieve all available system prompt templates."""
    return template_service.list_templates()


@router.get("/{template_id}", response_model=PromptTemplate)
async def get_template(template_id: str) -> PromptTemplate:
    """Retrieve a single prompt template by ID."""
    t = template_service.get_template(template_id)
    if not t:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template '{template_id}' not found.",
        )
    return t


@router.post("", response_model=PromptTemplate)
async def create_template(req: CreateTemplateRequest) -> PromptTemplate:
    """Create a new custom prompt template."""
    import uuid
    new_id = f"custom-{uuid.uuid4().hex[:8]}"
    t = PromptTemplate(
        id=new_id,
        name=req.name,
        version=1,
        description=req.description,
        system_prompt=req.system_prompt,
        model_family=req.model_family,
        is_preset=False,
    )
    return template_service.save_template(t)


@router.put("/{template_id}", response_model=PromptTemplate)
async def update_template(template_id: str, req: UpdateTemplateRequest) -> PromptTemplate:
    """Update an existing custom prompt template."""
    t = template_service.get_template(template_id)
    if not t:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found.")
    if t.is_preset:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify preset templates directly. Duplicate it first.",
        )

    if req.name is not None:
        t.name = req.name
    if req.description is not None:
        t.description = req.description
    if req.system_prompt is not None:
        t.system_prompt = req.system_prompt
    if req.model_family is not None:
        t.model_family = req.model_family

    return template_service.save_template(t)


@router.delete("/{template_id}")
async def delete_template(template_id: str):
    """Delete a custom prompt template."""
    success = template_service.delete_template(template_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete preset template or template does not exist.",
        )
    return {"status": "success", "message": f"Template '{template_id}' deleted."}


@router.post("/{template_id}/duplicate", response_model=PromptTemplate)
async def duplicate_template(template_id: str) -> PromptTemplate:
    """Duplicate an existing template (preset or custom) into a new editable template."""
    original = template_service.get_template(template_id)
    if not original:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found.")

    import uuid
    new_id = f"copy-{uuid.uuid4().hex[:8]}"
    copy_template = PromptTemplate(
        id=new_id,
        name=f"{original.name} (Copy)",
        version=1,
        description=f"Duplicated from {original.name}",
        system_prompt=original.system_prompt,
        model_family=original.model_family,
        is_preset=False,
    )
    return template_service.save_template(copy_template)
