from uuid import UUID
from pydantic import BaseModel


class ConversionTask(BaseModel):
    file_id: UUID
    file_path: str
    file_hash: str

