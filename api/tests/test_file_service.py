import pytest
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from api.app.services.file_service import FileService
from api.app.models import FileStatus


class TestFileService:
    def test_get_file_extension(self, file_service):
        assert file_service._get_file_extension("image.png") == "png"
        assert file_service._get_file_extension("document.PDF") == "pdf"
        assert file_service._get_file_extension("file.txt") == "txt"
        assert file_service._get_file_extension("noext") == ""

    def test_validate_file_valid_formats(self, file_service):
        for ext in ["png", "bmp", "jpg", "jpeg", "eps"]:
            upload_file = UploadFile(
                file=BytesIO(b"test"),
                filename=f"test.{ext}",
            )
            assert file_service._validate_file(upload_file) is True

    def test_validate_file_invalid_formats(self, file_service):
        for ext in ["txt", "doc", "pdf", "exe"]:
            upload_file = UploadFile(
                file=BytesIO(b"test"),
                filename=f"test.{ext}",
            )
            assert file_service._validate_file(upload_file) is False

    @pytest.mark.asyncio
    async def test_calculate_hash(self, file_service):
        test_file = file_service.originals_path / "test.bin"
        test_file.write_bytes(b"test content")

        hash1 = await file_service._calculate_hash(test_file)
        hash2 = await file_service._calculate_hash(test_file)

        assert hash1 == hash2
        assert len(hash1) == 64

        test_file.unlink()

    @pytest.mark.asyncio
    async def test_save_file_valid(self, file_service, db_session):
        session_id = uuid4()
        test_content = b"fake image data"

        upload_file = UploadFile(
            file=BytesIO(test_content),
            filename="test.png",
            headers={"content-type": "image/png"},
        )

        saved_file = await file_service.save_file(db_session, upload_file, session_id)

        assert saved_file is not None
        assert saved_file.original_filename == "test.png"
        assert saved_file.session_id == session_id
        assert saved_file.status == FileStatus.PENDING.value

    @pytest.mark.asyncio
    async def test_save_file_invalid_format(self, file_service, db_session):
        session_id = uuid4()

        upload_file = UploadFile(
            file=BytesIO(b"test"),
            filename="test.txt",
        )

        saved_file = await file_service.save_file(db_session, upload_file, session_id)
        assert saved_file is None

    @pytest.mark.asyncio
    async def test_get_files_by_session(self, file_service, db_session):
        session_id = uuid4()

        for i in range(3):
            upload_file = UploadFile(
                file=BytesIO(f"content {i}".encode()),
                filename=f"test{i}.png",
            )
            await file_service.save_file(db_session, upload_file, session_id)

        files = await file_service.get_files_by_session(db_session, session_id)
        assert len(files) == 3

    @pytest.mark.asyncio
    async def test_get_file_by_id(self, file_service, db_session):
        session_id = uuid4()

        upload_file = UploadFile(
            file=BytesIO(b"test content"),
            filename="test.png",
        )

        saved_file = await file_service.save_file(db_session, upload_file, session_id)
        retrieved_file = await file_service.get_file_by_id(db_session, saved_file.id)

        assert retrieved_file is not None
        assert retrieved_file.id == saved_file.id

    @pytest.mark.asyncio
    async def test_delete_file(self, file_service, db_session):
        session_id = uuid4()

        upload_file = UploadFile(
            file=BytesIO(b"test content"),
            filename="test.png",
        )

        saved_file = await file_service.save_file(db_session, upload_file, session_id)
        file_id = saved_file.id

        result = await file_service.delete_file(db_session, file_id)
        assert result is True

        deleted_file = await file_service.get_file_by_id(db_session, file_id)
        assert deleted_file is None

    @pytest.mark.asyncio
    async def test_cleanup_session_files(self, file_service, db_session):
        session_id = uuid4()

        for i in range(3):
            upload_file = UploadFile(
                file=BytesIO(f"content {i}".encode()),
                filename=f"test{i}.png",
            )
            await file_service.save_file(db_session, upload_file, session_id)

        cleaned = await file_service.cleanup_session_files(db_session, session_id)
        assert cleaned == 3

        files = await file_service.get_files_by_session(db_session, session_id)
        assert len(files) == 0

    @pytest.mark.asyncio
    async def test_update_file_status(self, file_service, db_session):
        session_id = uuid4()

        upload_file = UploadFile(
            file=BytesIO(b"test content"),
            filename="test.png",
        )

        saved_file = await file_service.save_file(db_session, upload_file, session_id)

        updated_file = await file_service.update_file_status(
            db_session,
            saved_file.id,
            FileStatus.PROCESSING,
        )

        assert updated_file.status == FileStatus.PROCESSING.value

        updated_file = await file_service.update_file_status(
            db_session,
            saved_file.id,
            FileStatus.COMPLETED,
            pdf_path="/path/to/pdf.pdf",
        )

        assert updated_file.status == FileStatus.COMPLETED.value
        assert updated_file.pdf_path == "/path/to/pdf.pdf"

