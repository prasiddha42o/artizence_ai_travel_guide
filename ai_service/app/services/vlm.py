import base64
import json
import logging
import re

import openai
from pydantic import BaseModel, ValidationError

from .. import prompts
from ..errors import ServiceError
from ..schemas import ChatMessage, PlaceContent, PlaceInfo, VlmGuess

logger = logging.getLogger(__name__)

CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


def parse_json(text, model: type[BaseModel]):
    cleaned = CODE_FENCE.sub("", text.strip())
    return model.model_validate_json(cleaned)


class VlmClient:
    """Talks to vLLM (or any OpenAI-compatible server) serving Qwen2.5-VL."""

    def __init__(self, client: openai.AsyncOpenAI, model: str):
        self.client = client
        self.model = model

    async def identify(self, image_jpeg: bytes) -> VlmGuess:
        image_b64 = base64.b64encode(image_jpeg).decode()
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                    {"type": "text", "text": prompts.IDENTIFY_PROMPT},
                ],
            }
        ]
        return await self._complete_json(messages, VlmGuess, temperature=0.0)

    async def generate_place_content(self, place: PlaceInfo) -> PlaceContent:
        messages = [
            {"role": "system", "content": prompts.PLACE_DETAILS_SYSTEM},
            {"role": "user", "content": prompts.PLACE_DETAILS_PROMPT.format(place_json=place.model_dump_json(indent=2))},
        ]
        return await self._complete_json(messages, PlaceContent, temperature=0.3)

    async def chat(self, system_prompt: str, history: list[ChatMessage], question: str) -> str:
        messages = [{"role": "system", "content": system_prompt}]
        messages += [{"role": m.role, "content": m.content} for m in history]
        messages.append({"role": "user", "content": question})
        return (await self._complete(messages, temperature=0.4)).strip()

    async def _complete_json(self, messages, model, temperature):
        """Ask for JSON and validate it. Retry once with a correction message if it is invalid."""
        text = await self._complete(messages, temperature, json_mode=True)
        try:
            return parse_json(text, model)
        except (ValidationError, json.JSONDecodeError) as exc:
            logger.warning("Invalid JSON from VLM, retrying once: %s", exc)
            retry_messages = messages + [
                {"role": "assistant", "content": text},
                {"role": "user", "content": prompts.INVALID_JSON_RETRY.format(error=_short_error(exc))},
            ]

        text = await self._complete(retry_messages, temperature, json_mode=True)
        try:
            return parse_json(text, model)
        except (ValidationError, json.JSONDecodeError):
            raise ServiceError("vlm_invalid_output", "The model did not return valid JSON.", 502)

    async def _complete(self, messages, temperature, json_mode=False):
        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=1024,
                **kwargs,
            )
        except openai.APIError as exc:
            logger.error("VLM request failed: %s", exc)
            raise ServiceError("vlm_unavailable", "The vision model is not reachable.", 503)
        return response.choices[0].message.content or ""


def _short_error(exc):
    if isinstance(exc, ValidationError) and exc.errors():
        first = exc.errors()[0]
        field = ".".join(str(p) for p in first["loc"])
        return f"{field}: {first['msg']}" if field else first["msg"]
    return str(exc)[:200]
