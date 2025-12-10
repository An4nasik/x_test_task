from fastapi import APIRouter
from api.app.services import jwt_service
from api.app.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token")
async def get_token():
    token = jwt_service.create_access_token()
    logger.info("token_issued")
    return {"access_token": token, "token_type": "bearer"}

