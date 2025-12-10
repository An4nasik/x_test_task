from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field


class FileResponse(BaseModel):
    id: UUID
    original_filename: str
    original_format: str
    status: str
    created_at: datetime
    pdf_available: bool = Field(default=False)

    class Config:
        from_attributes = True


class FileUploadResponse(BaseModel):
    file_id: UUID
    status: str
    message: str


class FileListResponse(BaseModel):
    files: list[FileResponse]
    total: int

