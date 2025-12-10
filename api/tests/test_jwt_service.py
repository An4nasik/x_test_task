import pytest
from datetime import datetime, timedelta
from uuid import uuid4

from api.app.services.jwt_service import JWTService
from api.app.config import settings


@pytest.fixture
def jwt_service_no_redis():
    return JWTService(redis=None)


class TestJWTService:
    def test_create_access_token(self, jwt_service_no_redis):
        token = jwt_service_no_redis.create_access_token()
        assert token is not None
        assert isinstance(token, str)
        assert len(token.split(".")) == 3

    def test_create_access_token_with_session_id(self, jwt_service_no_redis):
        session_id = uuid4()
        token = jwt_service_no_redis.create_access_token(session_id=session_id)
        assert token is not None

        payload = jwt_service_no_redis.decode_token(token)
        assert payload is not None
        assert payload["sub"] == str(session_id)

    def test_decode_valid_token(self, jwt_service_no_redis):
        session_id = uuid4()
        token = jwt_service_no_redis.create_access_token(session_id=session_id)

        payload = jwt_service_no_redis.decode_token(token)
        assert payload is not None
        assert payload["sub"] == str(session_id)
        assert payload["type"] == "access"

    def test_decode_invalid_token(self, jwt_service_no_redis):
        invalid_token = "invalid.token.here"
        payload = jwt_service_no_redis.decode_token(invalid_token)
        assert payload is None

    def test_decode_malformed_token(self, jwt_service_no_redis):
        malformed_token = "not_a_jwt"
        payload = jwt_service_no_redis.decode_token(malformed_token)
        assert payload is None

    def test_token_expiration_in_payload(self, jwt_service_no_redis):
        session_id = uuid4()
        token = jwt_service_no_redis.create_access_token(session_id=session_id)

        payload = jwt_service_no_redis.decode_token(token)
        assert "exp" in payload
        assert "iat" in payload

        exp_time = datetime.fromtimestamp(payload["exp"])
        now = datetime.utcnow()
        assert exp_time > now

    def test_hash_token(self, jwt_service_no_redis):
        token = "test_token_123"
        hash1 = jwt_service_no_redis._hash_token(token)
        hash2 = jwt_service_no_redis._hash_token(token)

        assert hash1 == hash2
        assert len(hash1) == 64

