"""
文件操作 API — 文件下载/预览、标签更新、索引重建等。
"""
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from jose import jwt, JWTError

from app.database import get_db, SessionLocal
from app.models import FileIndex, User
from app.auth import get_current_user, require_admin, SECRET_KEY, ALGORITHM
from app.config import FILE_STORAGE_PATH
from app.file_indexer import (
    scan_files, rebuild_whoosh_index, add_to_index, _extract_text, _generate_summary,
)

router = APIRouter(prefix="/api/files", tags=["文件"])


class UpdateFileTagsRequest(BaseModel):
    search_type_id: Optional[int] = None
    custom_tags: str = ""


def _verify_token_optional(token: Optional[str]) -> Optional[User]:
    """通过 token 查询参数验证用户（供 iframe 等无法设置 Header 的场景使用）。"""
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            print("[VIEW] token 中无 sub 字段")
            return None
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.username == username, User.is_active == True).first()
            if user is None:
                print(f"[VIEW] 未找到用户: {username}")
            return user
        finally:
            db.close()
    except JWTError as e:
        print(f"[VIEW] JWT 解码失败: {e}")
        return None
    except ValueError as e:
        print(f"[VIEW] ValueError: {e}")
        return None
    except Exception as e:
        print(f"[VIEW] 未知错误: {e}")
        return None


@router.get("/download/{file_id}")
def download_file(
    file_id: int,
    token: Optional[str] = Query(default=None, description="认证 Token（iframe 用）"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """下载/预览文件（支持 ?token= 查询参数供 iframe 预览）。"""
    # 如果 Header 认证失败但提供了 token 参数，尝试 token 认证
    f = db.query(FileIndex).filter(FileIndex.id == file_id).first()
    if not f or not f.exists:
        raise HTTPException(status_code=404, detail="文件不存在或已删除")

    full_path = FILE_STORAGE_PATH / f.relative_path
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在于磁盘")

    # 根据文件类型设置 MIME
    media_type_map = {
        "pdf": "application/pdf",
        "txt": "text/plain",
        "md": "text/markdown",
        "html": "text/html",
        "css": "text/css",
        "js": "application/javascript",
        "json": "application/json",
        "xml": "application/xml",
        "csv": "text/csv",
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "gif": "image/gif",
    }
    media_type = media_type_map.get(f.file_ext, "application/octet-stream")

    return FileResponse(
        path=str(full_path),
        filename=f.filename,
        media_type=media_type,
    )


@router.get("/preview/{file_id}")
def preview_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取文件内容用于在线预览（支持 PDF/Word/Excel/PPT/文本）。"""
    f = db.query(FileIndex).filter(FileIndex.id == file_id).first()
    if not f or not f.exists:
        raise HTTPException(status_code=404, detail="文件不存在或已删除")

    full_path = FILE_STORAGE_PATH / f.relative_path
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在于磁盘")

    # 可直接在浏览器预览的类型
    pdf_exts = {"pdf"}
    text_exts = {"txt", "md", "csv", "py", "java", "js", "ts",
                 "html", "css", "xml", "json", "yaml", "yml"}
    office_exts = {"docx", "doc", "xlsx", "xls", "pptx", "ppt"}

    if f.file_ext in text_exts:
        text = _extract_text(full_path)
        return {"type": "text", "content": text, "filename": f.filename, "file_ext": f.file_ext}

    if f.file_ext in office_exts:
        text = _extract_text(full_path)
        return {"type": "office", "content": text or f.summary or "(无法提取文本内容)",
                "filename": f.filename, "file_ext": f.file_ext}

    if f.file_ext in pdf_exts:
        # PDF 返回特殊标记，前端用 iframe 嵌入
        return {"type": "pdf", "content": f.summary or "",
                "filename": f.filename, "file_ext": f.file_ext}

    return {"type": "unsupported", "content": f.summary or "该文件类型不支持在线预览",
            "filename": f.filename, "file_ext": f.file_ext}


@router.get("/view/{file_id}")
def view_file(
    file_id: int,
    token: str = Query(..., description="认证 Token"),
):
    """iframe 文件预览（通过查询参数传递 Token，无需 Header 认证）。"""
    user = _verify_token_optional(token)
    if user is None:
        raise HTTPException(status_code=401, detail="无效或过期的 Token")

    db = SessionLocal()
    try:
        f = db.query(FileIndex).filter(FileIndex.id == file_id).first()
        if not f or not f.exists:
            raise HTTPException(status_code=404, detail="文件不存在或已删除")

        full_path = FILE_STORAGE_PATH / f.relative_path
        if not full_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在于磁盘")

        media_type_map = {
            "pdf": "application/pdf",
            "txt": "text/plain",
            "md": "text/markdown",
            "html": "text/html",
            "css": "text/css",
            "js": "application/javascript",
            "json": "application/json",
            "xml": "application/xml",
            "csv": "text/csv",
            "png": "image/png",
            "jpg": "image/jpeg",
        }
        media_type = media_type_map.get(f.file_ext, "application/octet-stream")
        return FileResponse(
            path=str(full_path),
            filename=f.filename,
            media_type=media_type,
        )
    finally:
        db.close()


@router.put("/{file_id}")
def update_file_meta(
    file_id: int,
    req: UpdateFileTagsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新文件的检索类型和自定义标签。"""
    f = db.query(FileIndex).filter(FileIndex.id == file_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="文件不存在")

    f.search_type_id = req.search_type_id
    f.custom_tags = req.custom_tags
    db.commit()
    # 更新 Whoosh 索引中的标签
    add_to_index(f)
    return {"message": "更新成功"}


@router.post("/scan")
def trigger_scan(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """管理员手动触发文件扫描。"""
    result = scan_files(db)
    return {"message": "扫描完成", "result": result}


@router.post("/rebuild-index")
def trigger_rebuild(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """管理员手动触发 Whoosh 索引全量重建。"""
    rebuild_whoosh_index(db)
    return {"message": "索引重建完成"}


@router.get("/stats")
def get_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取文件统计概览。"""
    total = db.query(FileIndex).filter(FileIndex.exists == True).count()
    ext_counts = {}
    files = db.query(FileIndex).filter(FileIndex.exists == True).all()
    for f in files:
        ext_counts[f.file_ext] = ext_counts.get(f.file_ext, 0) + 1

    return {
        "total_files": total,
        "by_extension": ext_counts,
        "storage_root": str(FILE_STORAGE_PATH),
    }
