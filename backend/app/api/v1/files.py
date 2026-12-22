"""文件上传与全员下载接口。"""

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import FileResponse

from app.core.deps import CurrentUser, DbSession
from app.core.response import request_id_of, success
from app.services.file_service import FileService


router = APIRouter(prefix="/files", tags=["文件"])


@router.post("/upload")
def upload(
    request: Request,
    db: DbSession,
    user: CurrentUser,
    file: UploadFile = File(...),
    biz_type: str = Form(...),
    biz_ref_type: str = Form(...),
    biz_ref_id: int = Form(...),
    client_token: str | None = Form(default=None),
):
    data = FileService.save(
        db,
        upload=file,
        biz_type=biz_type,
        biz_ref_type=biz_ref_type,
        biz_ref_id=biz_ref_id,
        uploaded_by=user.id,
        client_token=client_token,
    )
    return success(data, request_id_of(request))


@router.get("/{file_id}/download")
def download(file_id: int, request: Request, db: DbSession, user: CurrentUser):
    meta, path = FileService.get_path(db, file_id, user.id)
    # 文件流按 LLD 保持 Content-Disposition，HTTP 仍为 200；它不是 JSON envelope。
    return FileResponse(path, media_type=meta.mime_type, filename=meta.original_name)
