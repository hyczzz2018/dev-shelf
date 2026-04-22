"""Reference pattern for structured-output LLM client abstraction."""

from typing import Any, Protocol, TypeVar

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from config.settings import get_settings


ModelT = TypeVar("ModelT", bound=BaseModel)


class StructuredLLMClient(Protocol):
    def invoke_structured(self, prompt: str | list[dict[str, Any]], schema: type[ModelT]) -> ModelT:
        """Invoke a model and return a structured object."""


class BaseStructuredLLMClient:
    def __init__(self, llm: Any) -> None:
        self._llm = llm

    def invoke_structured(self, prompt: str | list[dict[str, Any]], schema: type[ModelT]) -> ModelT:
        structured_llm = self._llm.with_structured_output(schema)
        if isinstance(prompt, str):
            return structured_llm.invoke(prompt)
        return structured_llm.invoke([HumanMessage(content=prompt)])


class QwenStructuredLLMClient(BaseStructuredLLMClient):
    def __init__(self) -> None:
        settings = get_settings()
        if not settings.llm_api_key:
            raise ValueError("LLM_API_KEY/QWEN_API_KEY is not configured.")

        super().__init__(
            ChatOpenAI(
                api_key=settings.llm_api_key,
                base_url=settings.llm_base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1",
                model=settings.llm_model_name,
                temperature=0,
                timeout=settings.llm_timeout,
            )
        )


def get_llm_client() -> StructuredLLMClient:
    settings = get_settings()
    if settings.llm_provider != "qwen":
        raise ValueError(f"Unsupported LLM provider: {settings.llm_provider}")
    return QwenStructuredLLMClient()
