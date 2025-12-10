import asyncio
import pytest
from datetime import datetime, timedelta
from uuid import uuid4

from api.app.services.session_service import SessionService
from api.app.models import Session, Token


class TestSessionService:
    @pytest.mark.asyncio
    async def test_create_session(self, db_session):
        service = SessionService()
        session_id = uuid4()

        session = await service.create_session(
            db_session,
            session_id=session_id,
            user_agent="Mozilla/5.0",
            ip_address="127.0.0.1",
        )

        assert session is not None
        assert session.id == session_id
        assert session.user_agent == "Mozilla/5.0"
        assert session.ip_address == "127.0.0.1"
        assert session.expires_at > datetime.utcnow()

    @pytest.mark.asyncio
    async def test_create_session_without_id(self, db_session):
        service = SessionService()

        session = await service.create_session(db_session)

        assert session is not None
        assert session.id is not None

    @pytest.mark.asyncio
    async def test_get_session(self, db_session):
        service = SessionService()
        session_id = uuid4()

        created_session = await service.create_session(db_session, session_id=session_id)
        retrieved_session = await service.get_session(db_session, session_id)

        assert retrieved_session is not None
        assert retrieved_session.id == session_id

    @pytest.mark.asyncio
    async def test_get_session_not_found(self, db_session):
        service = SessionService()
        session_id = uuid4()

        session = await service.get_session(db_session, session_id)
        assert session is None

    @pytest.mark.asyncio
    async def test_is_session_valid(self, db_session):
        service = SessionService()
        session_id = uuid4()

        await service.create_session(db_session, session_id=session_id)
        is_valid = await service.is_session_valid(db_session, session_id)

        assert is_valid is True

    @pytest.mark.asyncio
    async def test_is_session_invalid_not_found(self, db_session):
        service = SessionService()
        session_id = uuid4()

        is_valid = await service.is_session_valid(db_session, session_id)
        assert is_valid is False

    @pytest.mark.asyncio
    async def test_is_session_expired(self, db_session):
        service = SessionService()
        session_id = uuid4()

        session = await service.create_session(db_session, session_id=session_id)
        session.expires_at = datetime.utcnow() - timedelta(minutes=1)
        await db_session.commit()

        is_valid = await service.is_session_valid(db_session, session_id)
        assert is_valid is False

    @pytest.mark.asyncio
    async def test_update_session_activity(self, db_session):
        service = SessionService()
        session_id = uuid4()

        created_session = await service.create_session(db_session, session_id=session_id)
        old_activity = created_session.last_activity_at

        await asyncio.sleep(0.1)

        updated_session = await service.update_session_activity(db_session, session_id)

        assert updated_session is not None
        assert updated_session.last_activity_at > old_activity

    @pytest.mark.asyncio
    async def test_create_token(self, db_session):
        service = SessionService()
        session_id = uuid4()

        await service.create_session(db_session, session_id=session_id)
        token = await service.create_token(
            db_session,
            session_id=session_id,
            token_hash="test_hash_123",
            token_type="access",
            metadata={"user": "test"},
        )

        assert token is not None
        assert token.session_id == session_id
        assert token.token_hash == "test_hash_123"
        assert token.token_type == "access"

    @pytest.mark.asyncio
    async def test_revoke_token(self, db_session):
        service = SessionService()
        session_id = uuid4()

        await service.create_session(db_session, session_id=session_id)
        token = await service.create_token(
            db_session,
            session_id=session_id,
            token_hash="test_hash_456",
            token_type="access",
        )

        success = await service.revoke_token(db_session, "test_hash_456")
        assert success is True

        revoked_token = await service.get_token(db_session, "test_hash_456")
        assert revoked_token.revoked_at is not None

    @pytest.mark.asyncio
    async def test_cleanup_expired_sessions(self, db_session):
        service = SessionService()

        session_id_1 = uuid4()
        session_id_2 = uuid4()

        session1 = await service.create_session(db_session, session_id=session_id_1)
        session2 = await service.create_session(db_session, session_id=session_id_2)

        session1.expires_at = datetime.utcnow() - timedelta(minutes=1)
        await db_session.commit()

        cleaned = await service.cleanup_expired_sessions(db_session)
        assert cleaned == 1

        still_valid = await service.get_session(db_session, session_id_2)
        assert still_valid is not None

