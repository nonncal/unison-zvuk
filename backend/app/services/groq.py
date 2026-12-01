import asyncio
import math
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.config import Settings
from app.domain.errors import DomainError

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"


class ChatMessage(BaseModel):
    content: str


class ChatChoice(BaseModel):
    finish_reason: Literal["stop"]
    message: ChatMessage


class ChatResponse(BaseModel):
    choices: Annotated[list[ChatChoice], Field(min_length=1, max_length=1)]


def unavailable() -> DomainError:
    return DomainError("DJ_UNAVAILABLE", "ИИ-диджей сейчас недоступен", 503)


def bad_response() -> DomainError:
    return DomainError(
        "DJ_BAD_RESPONSE", "ИИ-диджей не смог подобрать песни. Попробуйте ещё раз.", 503
    )


def retry_delay(response: httpx.Response, fallback: float) -> float:
    try:
        delay = float(response.headers.get("retry-after", ""))
    except ValueError:
        return fallback
    return max(fallback, delay) if math.isfinite(delay) else fallback


class Groq:
    def __init__(self, settings: Settings, client: httpx.AsyncClient) -> None:
        self.settings = settings
        self.client = client

    async def complete[Reply: BaseModel](
        self, system: str, context: str, output: type[Reply]
    ) -> Reply:
        key = self.settings.groq_api_key
        if key is None or not key.get_secret_value():
            raise unavailable()
        request = {
            "model": self.settings.groq_llm_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": context},
            ],
            "reasoning_effort": "low",
            # Some variety between requests; repeats are also excluded by room memory.
            "temperature": 0.9,
            "max_completion_tokens": 850,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "dj_reply",
                    "strict": True,
                    "schema": output.model_json_schema(),
                },
            },
        }
        try:
            async with asyncio.timeout(self.settings.groq_timeout_seconds):
                for attempt in range(3):
                    delay = 0.25 * 2**attempt
                    try:
                        response = await self.client.post(
                            GROQ_CHAT_URL,
                            headers={"Authorization": f"Bearer {key.get_secret_value()}"},
                            json=request,
                        )
                    except httpx.TransportError:
                        pass
                    else:
                        if response.is_success:
                            return self.parse(response, output)
                        # 400 json_validate_failed: the model broke the schema this time.
                        schema_miss = response.status_code == 400 and (
                            b"json_validate_failed" in response.content
                        )
                        if (
                            response.status_code != 429
                            and not response.is_server_error
                            and not schema_miss
                        ):
                            raise unavailable()
                        delay = retry_delay(response, delay)
                    if attempt < 2:
                        await asyncio.sleep(delay)
        except TimeoutError:
            raise DomainError(
                "DJ_TIMEOUT", "ИИ-диджей долго отвечает. Попробуйте ещё раз.", 503
            ) from None
        raise unavailable()

    @staticmethod
    def parse[Reply: BaseModel](response: httpx.Response, output: type[Reply]) -> Reply:
        try:
            result = ChatResponse.model_validate_json(response.content)
            return output.model_validate_json(result.choices[0].message.content)
        except ValidationError:
            raise bad_response() from None
