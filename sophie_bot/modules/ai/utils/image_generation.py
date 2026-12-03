from __future__ import annotations

from base64 import b64decode
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from stfu_tg import UploadPhoto

from sophie_bot.db.models.ai.ai_catalog import AIModelPurpose, AIProviderKind
from sophie_bot.db.models.ai.ai_mode import AIMode
from sophie_bot.modules.ai.utils.ai_catalog import get_catalog
from sophie_bot.utils.i18n import gettext as _

MAX_IMAGE_BYTES = 10 * 1024 * 1024


@dataclass(slots=True)
class ImageGenerationSession:
    # Exists only for a foreground Telegram request. Bytes never become a tool result.
    attempted: bool = False
    photo: UploadPhoto | None = None


class _Image(BaseModel):
    b64_json: str = Field(max_length=((MAX_IMAGE_BYTES + 2) // 3) * 4)
    media_type: str = "image/png"


class _ImageResponse(BaseModel):
    data: list[_Image] = Field(min_length=1, max_length=1)


def _image_filename(image_bytes: bytes) -> str:
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return "sophie-image.jpg"
    if len(image_bytes) >= 12 and image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        return "sophie-image.webp"
    return "sophie-image.png"


def build_generated_upload_photo(image_bytes: bytes) -> UploadPhoto:
    return UploadPhoto("generated-image", image_bytes, _image_filename(image_bytes), alt=_("Generated image"))


async def generate_image(prompt: str, mode: AIMode, *, redis: Redis) -> bytes:
    current = await get_catalog(redis=redis)
    role = current.role_for(mode, AIModelPurpose.image_generation)
    if role is None:
        raise ValueError("No image generation model configured")
    model = current.models[role.model_name]
    provider = model.provider
    if provider.kind is not AIProviderKind.openrouter or not provider.api_key:
        raise ValueError("Image generation requires a configured OpenRouter provider")
    # Dedicated image endpoint: no chat history, attachments, model extra_params or SDK retries.
    async with httpx.AsyncClient(timeout=180) as client:
        response = await client.post(
            "https://openrouter.ai/api/v1/images",
            headers={"Authorization": f"Bearer {provider.api_key}"},
            json={"model": model.api_name, "prompt": prompt, "n": 1, "response_format": "b64_json"},
        )
        response.raise_for_status()
    image = _ImageResponse.model_validate_json(response.content).data[0]
    if image.media_type not in {"image/png", "image/jpeg", "image/webp"}:
        raise ValueError("Unsupported generated image format")
    image_bytes = b64decode(image.b64_json, validate=True)
    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("Invalid generated image size")
    return image_bytes
