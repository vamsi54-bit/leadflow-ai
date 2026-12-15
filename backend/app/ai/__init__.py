"""Provider-agnostic AI building blocks.

The service layer owns persistence and human review. This package owns the
provider contract, the Gemini REST adapter, prompt construction and strict
output validation. No module here imports FastAPI.
"""

from app.ai.gemini import GeminiProvider
from app.ai.prompts import PROMPT_VERSION, build_prompt
from app.ai.provider import AIProvider, ProviderOutput
from app.ai.validation import CONTENT_MODELS, validate_content

__all__ = [
    "AIProvider",
    "CONTENT_MODELS",
    "GeminiProvider",
    "PROMPT_VERSION",
    "ProviderOutput",
    "build_prompt",
    "validate_content",
]
