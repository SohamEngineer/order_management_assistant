"""Stores public images in Cloudflare R2, which speaks the same API as Amazon S3."""

import asyncio
import logging
import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError

logger = logging.getLogger(__name__)


def detect_image(data: bytes) -> tuple[str, str] | None:
    """Return (extension, content type) from the first bytes, or None if not allowed."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


class ImageStorage:
    def __init__(self, settings: Settings) -> None:
        self.bucket = settings.r2_bucket
        self.public_url = settings.r2_public_url.rstrip("/")
        self.client = boto3.client(
            "s3",
            endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=settings.r2_access_key_id,
            aws_secret_access_key=settings.r2_secret_access_key.get_secret_value(),
            region_name="auto",
            config=Config(connect_timeout=5, read_timeout=20, retries={"total_max_attempts": 2}),
        )

    async def save(self, data: bytes, extension: str, content_type: str) -> str:
        """Upload the image under a random name and return its public URL."""
        key = f"menu/{uuid.uuid4().hex}.{extension}"
        try:
            # boto3 is not async, so it runs in a thread to keep the server responsive.
            await asyncio.to_thread(
                self.client.put_object,
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                CacheControl="public, max-age=31536000, immutable",
            )
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Image upload failed")
            raise ServiceUnavailableError("The image could not be stored. Try again.") from exc
        return f"{self.public_url}/{key}"

    async def delete(self, url: str) -> None:
        """Remove an old image. A failure is logged only: the new image is already saved."""
        prefix = f"{self.public_url}/"
        if not url.startswith(prefix):
            return
        key = url.removeprefix(prefix)
        try:
            await asyncio.to_thread(self.client.delete_object, Bucket=self.bucket, Key=key)
        except (BotoCoreError, ClientError):
            logger.exception("Old image could not be deleted: %s", key)
