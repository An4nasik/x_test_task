import hashlib
import json
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from jose import JWTError, jwt
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from api.app.config import settings
from api.app.logging import get_logger

logger = get_logger(__name__)


class JWTService:
    def __init__(self, redis: Redis | None = None):
        self.secret_key = settings.jwt_secret_key
        self.algorithm = settings.jwt_algorithm
        self.expire_minutes = settings.jwt_access_token_expire_minutes
        self.redis = redis
        self.token_cache_ttl = 3600

    def _hash_token(self, token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def create_access_token(
        self,
        session_id: UUID | None = None,
        metadata: dict | None = None,
    ) -> str:
        if session_id is None:
            session_id = uuid4()

        expire = datetime.utcnow() + timedelta(minutes=self.expire_minutes)
        to_encode = {
            "sub": str(session_id),
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "access",
        }

        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        logger.info(
            "access_token_created",
            session_id=str(session_id),
            expires_in_minutes=self.expire_minutes,
        )
        return encoded_jwt

    def decode_token(self, token: str) -> dict | None:
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return payload
        except JWTError as e:
            logger.warning("token_decode_failed", error=str(e))
            return None

    async def validate_token(self, token: str, db_session: AsyncSession) -> UUID | None:
        payload = self.decode_token(token)
        if not payload:
            return None

        session_id_str = payload.get("sub")
        if not session_id_str:
            return None

        try:
            session_id = UUID(session_id_str)
        except ValueError:
            logger.warning("invalid_session_id_format", session_id=session_id_str)
            return None

        token_hash = self._hash_token(token)

        if self.redis:
            cached = await self._get_cached_token(token_hash)
            if cached is not None:
                if cached.get("revoked"):
                    logger.warning("token_revoked", session_id=str(session_id))
                    return None
                return session_id

        expires_at = datetime.fromtimestamp(payload.get("exp", 0))
        if expires_at < datetime.utcnow():
            logger.warning("token_expired", session_id=str(session_id))
            return None

        logger.info("token_validated", session_id=str(session_id))
        return session_id

    async def revoke_token(self, token: str) -> bool:
        token_hash = self._hash_token(token)

        if self.redis:
            await self._cache_token(
                token_hash,
                {
                    "revoked": True,
                    "revoked_at": datetime.utcnow().isoformat(),
                },
            )

        logger.info("token_revoked", token_hash=token_hash)
        return True

    async def _cache_token(self, token_hash: str, data: dict) -> None:
        if not self.redis:
            return

        try:
            await self.redis.setex(
                f"token:{token_hash}",
                self.token_cache_ttl,
                json.dumps(data),
            )
        except Exception as e:
            logger.error("token_cache_error", error=str(e), token_hash=token_hash)

    async def _get_cached_token(self, token_hash: str) -> dict | None:
        if not self.redis:
            return None

        try:
            cached = await self.redis.get(f"token:{token_hash}")
            if cached:
                return json.loads(cached)
            return None
        except Exception as e:
            logger.error("token_cache_get_error", error=str(e), token_hash=token_hash)
            return None


jwt_service = JWTService()

