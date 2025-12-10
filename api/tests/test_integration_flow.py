import pytest
from io import BytesIO
from uuid import uuid4

from fastapi import UploadFile

from api.app.services.file_service import FileService
from api.app.services.session_service import SessionService
from api.app.services.jwt_service import JWTService
from api.app.services.cache_service import CacheService
from api.app.models import FileStatus


class TestConversionFlow:
    @pytest.mark.asyncio
    async def test_complete_conversion_flow(
        self, db_session, file_service, session_service, jwt_service_no_redis
    ):
        session_id = uuid4()

        session = await session_service.create_session(
            db_session, session_id=session_id, user_agent="Test", ip_address="127.0.0.1"
        )
        assert session is not None

        token = jwt_service_no_redis.create_access_token(session_id=session_id)
        assert token is not None

        payload = jwt_service_no_redis.decode_token(token)
        assert payload["sub"] == str(session_id)

        upload_file = UploadFile(
            file=BytesIO(b"fake image data"),
            filename="test.png",
        )

        saved_file = await file_service.save_file(db_session, upload_file, session_id)
        assert saved_file is not None
        assert saved_file.status == FileStatus.PENDING.value

        updated_file = await file_service.update_file_status(
            db_session, saved_file.id, FileStatus.PROCESSING
        )
        assert updated_file.status == FileStatus.PROCESSING.value

        final_file = await file_service.update_file_status(
            db_session,
            saved_file.id,
            FileStatus.COMPLETED,
            pdf_path="/storage/pdfs/test.pdf",
        )
        assert final_file.status == FileStatus.COMPLETED.value
        assert final_file.pdf_path == "/storage/pdfs/test.pdf"

    @pytest.mark.asyncio
    async def test_session_cleanup_flow(
        self, db_session, file_service, session_service
    ):
        session_id = uuid4()

        session = await session_service.create_session(db_session, session_id=session_id)
        assert session is not None

        for i in range(2):
            upload_file = UploadFile(
                file=BytesIO(f"content {i}".encode()),
                filename=f"test{i}.png",
            )
            await file_service.save_file(db_session, upload_file, session_id)

        files_before = await file_service.get_files_by_session(db_session, session_id)
        assert len(files_before) == 2

        cleaned = await file_service.cleanup_session_files(db_session, session_id)
        assert cleaned == 2

        files_after = await file_service.get_files_by_session(db_session, session_id)
        assert len(files_after) == 0

    @pytest.mark.asyncio
    async def test_multiple_sessions_isolation(
        self, db_session, file_service, session_service
    ):
        session_id_1 = uuid4()
        session_id_2 = uuid4()

        await session_service.create_session(db_session, session_id=session_id_1)
        await session_service.create_session(db_session, session_id=session_id_2)

        upload_file_1 = UploadFile(
            file=BytesIO(b"content 1"),
            filename="test1.png",
        )
        upload_file_2 = UploadFile(
            file=BytesIO(b"content 2"),
            filename="test2.png",
        )

        await file_service.save_file(db_session, upload_file_1, session_id_1)
        await file_service.save_file(db_session, upload_file_2, session_id_2)

        files_session_1 = await file_service.get_files_by_session(db_session, session_id_1)
        files_session_2 = await file_service.get_files_by_session(db_session, session_id_2)

        assert len(files_session_1) == 1
        assert len(files_session_2) == 1
        assert files_session_1[0].original_filename == "test1.png"
        assert files_session_2[0].original_filename == "test2.png"

    @pytest.mark.asyncio
    async def test_token_validation_flow(
        self, db_session, session_service, jwt_service_no_redis
    ):
        session_id = uuid4()

        await session_service.create_session(db_session, session_id=session_id)

        token = jwt_service_no_redis.create_access_token(session_id=session_id)

        payload = jwt_service_no_redis.decode_token(token)
        assert payload is not None

        retrieved_session_id_str = payload["sub"]
        assert retrieved_session_id_str == str(session_id)

        is_valid = await session_service.is_session_valid(
            db_session, uuid4()
        )
        assert is_valid is False

        is_valid = await session_service.is_session_valid(db_session, session_id)
        assert is_valid is True


@pytest.fixture
def jwt_service_no_redis():
    from api.app.services.jwt_service import JWTService

    return JWTService(redis=None)

