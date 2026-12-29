"""Rules for menu item images."""

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import FileTooLargeError, NotFoundError, UnsupportedFileTypeError
from app.models import MenuItem
from app.services.image_storage import ImageStorage, detect_image

MAX_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MB


class MenuImageService:
    def __init__(self, session: AsyncSession, storage: ImageStorage) -> None:
        self.session = session
        self.storage = storage

    async def replace(self, item_id: int, file: UploadFile) -> MenuItem:
        item = await self.session.get(MenuItem, item_id)
        if item is None:
            raise NotFoundError("Menu item not found.", code="menu_item_not_found")

        data = await file.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            raise FileTooLargeError("The image must be 2 MB or smaller.")
        detected = detect_image(data)
        if detected is None:
            raise UnsupportedFileTypeError("Upload a JPEG, PNG or WebP image.")

        old_url = item.image_url
        extension, content_type = detected
        item.image_url = await self.storage.save(data, extension, content_type)
        await self.session.commit()
        if old_url:
            await self.storage.delete(old_url)
        return item
