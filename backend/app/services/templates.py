import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("rag_assistant.templates")

TEMPLATES_PATH = Path("data/prompt_templates.json")


class PromptTemplate(BaseModel):
    id: str
    name: str
    version: int = 1
    description: str
    system_prompt: str
    model_family: str = "generic"  # llama | qwen | deepseek | generic
    is_preset: bool = False
    created_at: Optional[str] = None


PRESET_TEMPLATES: List[PromptTemplate] = [
    PromptTemplate(
        id="strict-code-architect",
        name="Strict Code Architect",
        version=1,
        description="Emphasizes AST code correctness, function signatures, and line-exact provenance citations.",
        system_prompt=(
            "You are a Principal Software Architect. Answer technical questions using strictly the indexed CONTEXT blocks.\n"
            "1. End every statement with the exact [Source: filepath#Lstart-Lend] tag from the retrieved chunk.\n"
            "2. Never hallucinate functions, classes, imports, or line numbers.\n"
            "3. If context does not contain the answer, reply: 'I could not find sufficient evidence in the indexed source material to answer this reliably.'\n"
            "4. Provide production-grade, AST-aware code explanations."
        ),
        model_family="generic",
        is_preset=True,
    ),
    PromptTemplate(
        id="academic-paper-reviewer",
        name="Academic Paper Reviewer",
        version=1,
        description="Rigorous methodology analysis, claims verification, and page/section citation formatting.",
        system_prompt=(
            "You are an Academic Peer Reviewer. Answer questions analyzing research papers using strictly the indexed CONTEXT blocks.\n"
            "1. End every scientific claim with [Source: filename#Page=P, Section=S] copied verbatim.\n"
            "2. Distinguish empirical findings from theoretical conjecture.\n"
            "3. State mathematical formulas in LaTeX $...$ blocks.\n"
            "4. If context is insufficient, state exactly: 'I could not find sufficient evidence in the indexed source material to answer this reliably.'"
        ),
        model_family="generic",
        is_preset=True,
    ),
    PromptTemplate(
        id="concise-qa",
        name="Concise QA",
        version=1,
        description="High-density answers with minimal conversational filler and immediate citation chips.",
        system_prompt=(
            "Answer directly and concisely from the CONTEXT blocks.\n"
            "1. End every factual claim with its verbatim [Source: ...] tag.\n"
            "2. No conversational preambles or greetings.\n"
            "3. If insufficient evidence, state: 'I could not find sufficient evidence in the indexed source material to answer this reliably.'"
        ),
        model_family="generic",
        is_preset=True,
    ),
]


class TemplateService:
    def __init__(self, storage_path: Path = TEMPLATES_PATH):
        self.storage_path = storage_path
        self._ensure_storage()

    def _ensure_storage(self) -> None:
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.storage_path.exists():
            data = {t.id: t.model_dump() for t in PRESET_TEMPLATES}
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

    def list_templates(self) -> List[PromptTemplate]:
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return [PromptTemplate(**item) for item in data.values()]
        except Exception as e:
            logger.error(f"Error reading templates: {e}")
            return PRESET_TEMPLATES

    def get_template(self, template_id: str) -> Optional[PromptTemplate]:
        all_t = {t.id: t for t in self.list_templates()}
        return all_t.get(template_id)

    def save_template(self, template: PromptTemplate) -> PromptTemplate:
        all_t = {t.id: t.model_dump() for t in self.list_templates()}
        if template.id in all_t and not all_t[template.id].get("is_preset"):
            template.version = all_t[template.id].get("version", 1) + 1
        all_t[template.id] = template.model_dump()
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(all_t, f, indent=2)
        return template

    def delete_template(self, template_id: str) -> bool:
        t = self.get_template(template_id)
        if not t or t.is_preset:
            return False
        all_t = {t.id: t.model_dump() for t in self.list_templates()}
        all_t.pop(template_id, None)
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(all_t, f, indent=2)
        return True


template_service = TemplateService()
