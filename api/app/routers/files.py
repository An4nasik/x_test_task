from pathlib import Path
from uuid import UUID
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse as FastAPIFileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from api.app.database import get_db
from api.app.dependencies import get_current_session
from api.app.models import FileStatus
from api.app.schemas import FileListResponse, FileResponse, FileUploadResponse
from api.app.services import file_service, rabbitmq_service
from api.app.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/files", tags=["files"])


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    session_id: UUID = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    logger.info("upload_request", filename=file.filename, session_id=str(session_id))

    db_file = await file_service.save_file(db, file, session_id)

    if db_file is None:
        raise HTTPException(status_code=400, detail="Invalid file format or save error")

    if db_file.status == FileStatus.PENDING.value:
        task = file_service.create_conversion_task(db_file)
        await rabbitmq_service.publish_task(task)

    return FileUploadResponse(
        file_id=db_file.id,
        status=db_file.status,
        message="File uploaded successfully",
    )


@router.get("", response_model=FileListResponse)
async def list_files(
    session_id: UUID = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    files = await file_service.get_files_by_session(db, session_id)

    file_responses = [
        FileResponse(
            id=f.id,
            original_filename=f.original_filename,
            original_format=f.original_format,
            status=f.status,
            created_at=f.created_at,
            pdf_available=(f.status == FileStatus.COMPLETED.value),
        )
        for f in files
    ]

    return FileListResponse(files=file_responses, total=len(file_responses))


@router.get("/{file_id}/original")
async def download_original(
    file_id: UUID,
    session_id: UUID = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    db_file = await file_service.get_file_by_id(db, file_id)

    if db_file is None or db_file.session_id != session_id:
        raise HTTPException(status_code=404, detail="File not found")

    file_path = Path(db_file.original_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FastAPIFileResponse(
        path=file_path,
        filename=db_file.original_filename,
        media_type="application/octet-stream",
    )


@router.get("/{file_id}/pdf")
async def download_pdf(
    file_id: UUID,
    session_id: UUID = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    db_file = await file_service.get_file_by_id(db, file_id)

    if db_file is None or db_file.session_id != session_id:
        raise HTTPException(status_code=404, detail="File not found")

    if db_file.status != FileStatus.COMPLETED.value:
        raise HTTPException(
            status_code=202,
            detail=f"PDF is not ready yet. Current status: {db_file.status}",
        )

    if db_file.pdf_path is None:
        raise HTTPException(status_code=404, detail="PDF not found")

    file_path = Path(db_file.pdf_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="PDF not found on disk")

    pdf_filename = f"{db_file.original_filename.rsplit('.', 1)[0]}.pdf"

    return FastAPIFileResponse(path=file_path, filename=pdf_filename, media_type="application/pdf")

