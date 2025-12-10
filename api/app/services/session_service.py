from datetime import datetime, timedelta
from uuid import UUID
import json

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from api.app.models import Session, Token
from api.app.config import settings
from api.app.logging import get_logger

logger = get_logger(__name__)


class SessionService:
    async def create_session(
        self,
        db: AsyncSession,
        session_id: UUID | None = None,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> Session:
        if session_id is None:
            from uuid import uuid4
            session_id = uuid4()

        expires_at = datetime.utcnow() + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )
        session = Session(
            id=session_id,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address,
            last_activity_at=datetime.utcnow(),
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)
        logger.info(
            "session_created",
            session_id=str(session_id),
            ip_address=ip_address,
        )
        return session

    async def get_session(self, db: AsyncSession, session_id: UUID) -> Session | None:
        result = await db.execute(select(Session).where(Session.id == session_id))
        return result.scalar_one_or_none()

    async def is_session_valid(self, db: AsyncSession, session_id: UUID) -> bool:
        session = await self.get_session(db, session_id)
        if session is None:
            return False
        return session.expires_at > datetime.utcnow()

    async def update_session_activity(
        self, db: AsyncSession, session_id: UUID
    ) -> Session | None:
        session = await self.get_session(db, session_id)
        if session:
            session.last_activity_at = datetime.utcnow()
            await db.commit()
            await db.refresh(session)
            logger.info("session_activity_updated", session_id=str(session_id))
        return session

    async def create_token(
        self,
        db: AsyncSession,
        session_id: UUID,
        token_hash: str,
        token_type: str = "access",
        metadata: dict | None = None,
    ) -> Token:
        expires_at = datetime.utcnow() + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )
        token = Token(
            session_id=session_id,
            token_hash=token_hash,
            token_type=token_type,
            expires_at=expires_at,
            token_metadata=json.dumps(metadata) if metadata else None,
        )
        db.add(token)
        await db.commit()
        await db.refresh(token)
        logger.info("token_stored", session_id=str(session_id), token_type=token_type)
        return token

    async def get_token(self, db: AsyncSession, token_hash: str) -> Token | None:
        result = await db.execute(
            select(Token).where(Token.token_hash == token_hash)
        )
        return result.scalar_one_or_none()

    async def revoke_token(self, db: AsyncSession, token_hash: str) -> bool:
        token = await self.get_token(db, token_hash)
        if token:
            token.revoked_at = datetime.utcnow()
            await db.commit()
            logger.info("token_revoked_in_db", token_hash=token_hash)
            return True
        return False

    async def cleanup_expired_sessions(self, db: AsyncSession) -> int:
        result = await db.execute(
            select(Session).where(Session.expires_at < datetime.utcnow())
        )
        expired_sessions = result.scalars().all()
        for session in expired_sessions:
            await db.delete(session)
        await db.commit()
        logger.info("expired_sessions_cleaned", count=len(expired_sessions))
        return len(expired_sessions)

    async def cleanup_expired_tokens(self, db: AsyncSession) -> int:
        result = await db.execute(
            select(Token).where(Token.expires_at < datetime.utcnow())
        )
        expired_tokens = result.scalars().all()
        for token in expired_tokens:
            await db.delete(token)
        await db.commit()
        logger.info("expired_tokens_cleaned", count=len(expired_tokens))
        return len(expired_tokens)


session_service = SessionService()

