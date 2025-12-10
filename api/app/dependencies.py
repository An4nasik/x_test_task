from uuid import UUID
from fastapi import Depends, HTTPException, Header
from sqlalchemy.ext.asyncio import AsyncSession
from api.app.database import get_db
from api.app.services import jwt_service, session_service
from api.app.logging import get_logger

logger = get_logger(__name__)


async def get_current_session(
    authorization: str = Header(...), db: AsyncSession = Depends(get_db)
) -> UUID:
    if not authorization.startswith("Bearer "):
        logger.warning("invalid_auth_header")
        raise HTTPException(status_code=401, detail="Invalid authorization header")

    token = authorization.replace("Bearer ", "")
    payload = jwt_service.decode_token(token)

    if payload is None:
        logger.warning("invalid_token")
        raise HTTPException(status_code=401, detail="Invalid token")

    session_id_str = payload.get("sub")
    if not session_id_str:
        logger.warning("session_id_missing_in_token")
        raise HTTPException(status_code=401, detail="Invalid token")

    try:
        session_id = UUID(session_id_str)
    except ValueError:
        logger.warning("invalid_session_id_format", session_id=session_id_str)
        raise HTTPException(status_code=401, detail="Invalid token")

    is_valid = await session_service.is_session_valid(db, session_id)
    if not is_valid:
        existing_session = await session_service.get_session(db, session_id)
        if existing_session is None:
            await session_service.create_session(db, session_id)
            logger.info("session_auto_created", session_id=str(session_id))

    return session_id

