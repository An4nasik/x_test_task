import hashlib
import shutil
from datetime import datetime
from pathlib import Path
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.app.models import File, FileStatus
from api.app.config import settings
from api.app.services.cache_service import cache_service
from api.app.logging import get_logger
from shared import ConversionTask

logger = get_logger(__name__)

ALLOWED_EXTENSIONS = {"png", "bmp", "jpg", "jpeg", "eps"}


class FileService:
    def __init__(self):
        self.storage_path = Path(settings.storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.originals_path = self.storage_path / "originals"
        self.pdfs_path = self.storage_path / "pdfs"
        self.originals_path.mkdir(exist_ok=True)
        self.pdfs_path.mkdir(exist_ok=True)

    def _get_file_extension(self, filename: str) -> str:
        return filename.rsplit(".", 1)[1].lower() if "." in filename else ""

    def _validate_file(self, file: UploadFile) -> bool:
        ext = self._get_file_extension(file.filename or "")
        return ext in ALLOWED_EXTENSIONS

    async def _calculate_hash(self, file_path: Path) -> str:
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    async def save_file(
        self, db: AsyncSession, file: UploadFile, session_id: UUID
    ) -> File | None:
        if not self._validate_file(file):
            logger.warning("invalid_file_format", filename=file.filename)
            return None

        ext = self._get_file_extension(file.filename or "")
        file_id = UUID(int=0)

        original_path = self.originals_path / f"{file_id}.{ext}"

        try:
            with open(original_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            file_hash = await self._calculate_hash(original_path)

            cached_pdf = await cache_service.get_cached_pdf(file_hash)

            db_file = File(
                session_id=session_id,
                original_filename=file.filename or "unknown",
                original_format=ext,
                original_path=str(original_path),
                file_hash=file_hash,
                status=FileStatus.PENDING.value,
            )

            if cached_pdf:
                db_file.pdf_path = cached_pdf
                db_file.status = FileStatus.COMPLETED.value
                logger.info("file_from_cache", file_hash=file_hash)

            db.add(db_file)
            await db.commit()
            await db.refresh(db_file)

            final_path = self.originals_path / f"{db_file.id}.{ext}"
            original_path.rename(final_path)
            db_file.original_path = str(final_path)
            await db.commit()
            await db.refresh(db_file)

            logger.info(
                "file_saved",
                file_id=str(db_file.id),
                filename=file.filename,
                status=db_file.status,
            )

            return db_file

        except Exception as e:
            logger.error("file_save_error", error=str(e), filename=file.filename)
            if original_path.exists():
                original_path.unlink()
            return None

    async def get_files_by_session(
        self, db: AsyncSession, session_id: UUID
    ) -> list[File]:
        result = await db.execute(
            select(File)
            .where(File.session_id == session_id)
            .order_by(File.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_file_by_id(self, db: AsyncSession, file_id: UUID) -> File | None:
        result = await db.execute(select(File).where(File.id == file_id))
        return result.scalar_one_or_none()

    async def delete_file(
        self, db: AsyncSession, file_id: UUID, invalidate_cache: bool = True
    ) -> bool:
        file = await self.get_file_by_id(db, file_id)
        if not file:
            return False

        try:
            original_path = Path(file.original_path)
            if original_path.exists():
                original_path.unlink()

            if file.pdf_path:
                pdf_path = Path(file.pdf_path)
                if pdf_path.exists():
                    pdf_path.unlink()

            if invalidate_cache:
                await cache_service.invalidate_cache(file.file_hash)

            await db.delete(file)
            await db.commit()

            logger.info(
                "file_deleted",
                file_id=str(file_id),
                original_filename=file.original_filename,
            )
            return True
        except Exception as e:
            logger.error("file_delete_error", error=str(e), file_id=str(file_id))
            return False

    async def cleanup_session_files(
        self, db: AsyncSession, session_id: UUID
    ) -> int:
        files = await self.get_files_by_session(db, session_id)
        deleted_count = 0

        for file in files:
            if await self.delete_file(db, file.id, invalidate_cache=True):
                deleted_count += 1

        logger.info(
            "session_files_cleaned",
            session_id=str(session_id),
            count=deleted_count,
        )
        return deleted_count

    async def update_file_status(
        self,
        db: AsyncSession,
        file_id: UUID,
        status: FileStatus,
        pdf_path: str | None = None,
        error_message: str | None = None,
    ) -> File | None:
        file = await self.get_file_by_id(db, file_id)
        if not file:
            return None

        file.status = status.value
        if pdf_path:
            file.pdf_path = pdf_path
        if error_message:
            file.error_message = error_message
        file.updated_at = datetime.utcnow()

        await db.commit()
        await db.refresh(file)

        logger.info(
            "file_status_updated",
            file_id=str(file_id),
            status=status.value,
        )
        return file

    def create_conversion_task(self, file: File) -> ConversionTask:
        return ConversionTask(
            file_id=file.id, file_path=file.original_path, file_hash=file.file_hash
        )


file_service = FileService()

