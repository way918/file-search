"""
系统设置 API — 站点名称修改、文件存储路径配置等。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.models import SystemSetting, User
from app.auth import require_admin
from app.config import SITE_NAME, FILE_STORAGE_PATH, ROOT_DIR, CONFIG_PATH
from app.file_indexer import scan_files

import yaml
import os
from typing import List, Optional
from pathlib import Path as PathLib

router = APIRouter(prefix="/api/settings", tags=["系统设置"])


class SiteNameRequest(BaseModel):
    site_name: str


class FilePathInfo(BaseModel):
    current_path: str
    is_accessible: bool
    file_count: int = 0


class FileStoragePathRequest(BaseModel):
    path: str


@router.get("/site-name")
def get_site_name(db: Session = Depends(get_db)):
    """获取站点名称（优先读取数据库中的自定义名称）。"""
    setting = db.query(SystemSetting).filter(SystemSetting.key == "site_name").first()
    name = setting.value if setting else SITE_NAME
    return {"site_name": name}


@router.put("/site-name")
def update_site_name(
    req: SiteNameRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """管理员修改站点名称。"""
    setting = db.query(SystemSetting).filter(SystemSetting.key == "site_name").first()
    if setting:
        setting.value = req.site_name
    else:
        setting = SystemSetting(key="site_name", value=req.site_name)
        db.add(setting)
    db.commit()
    return {"site_name": req.site_name}


@router.get("/file-path-info", response_model=FilePathInfo)
def get_file_path_info(
    current_user: User = Depends(require_admin),
):
    """获取当前文件存储路径信息。"""
    from app.models import FileIndex
    from app.database import SessionLocal
    db2 = SessionLocal()
    try:
        count = db2.query(FileIndex).filter(FileIndex.exists == True).count()
    finally:
        db2.close()

    # 优先读取运行时设置
    db = SessionLocal()
    try:
        override = db.query(SystemSetting).filter(SystemSetting.key == "file_storage_root").first()
        current_path = override.value if override else str(FILE_STORAGE_PATH)
    finally:
        db.close()

    p = os.path.normpath(current_path)
    return FilePathInfo(
        current_path=p,
        is_accessible=os.path.isdir(p),
        file_count=count,
    )


class PathEntry(BaseModel):
    name: str
    path: str
    is_directory: bool


def _get_drives() -> List[PathEntry]:
    """获取系统盘符列表（Windows）或根目录（Linux/Mac）。"""
    import platform
    entries = []
    if platform.system() == "Windows":
        import string
        for letter in string.ascii_uppercase:
            root = f"{letter}:\\"
            if os.path.exists(root):
                entries.append(PathEntry(name=root, path=root, is_directory=True))
    else:
        entries.append(PathEntry(name="/", path="/", is_directory=True))
        # 常见挂载点
        for p in ["/mnt", "/media", "/home"]:
            if os.path.isdir(p):
                entries.append(PathEntry(name=p, path=p, is_directory=True))
    return entries


@router.get("/browse-path")
def browse_path(
    path: Optional[str] = None,
    current_user: User = Depends(require_admin),
):
    """浏览服务器文件系统目录，返回子目录/盘符列表（供前端目录选择器使用）。"""
    # 无 path 或 path 为空 → 返回盘符列表
    if not path or not path.strip():
        return {"current_path": "", "entries": _get_drives()}

    target = os.path.normpath(path.strip())
    if not os.path.exists(target):
        raise HTTPException(status_code=404, detail=f"路径不存在: {target}")

    # 如果是文件而非目录，返回其父目录
    if not os.path.isdir(target):
        target = os.path.dirname(target)
        if not target:
            return {"current_path": "", "entries": _get_drives()}

    # 读取子目录（不显示隐藏文件夹）
    entries = []
    try:
        for name in sorted(os.listdir(target)):
            full = os.path.join(target, name)
            if os.path.isdir(full) and not name.startswith("."):
                entries.append(PathEntry(name=name, path=full, is_directory=True))
    except PermissionError:
        raise HTTPException(status_code=403, detail=f"无权访问: {target}")

    # 添加返回上级的选项
    parent = os.path.dirname(target)
    if parent and parent != target:
        entries.insert(0, PathEntry(name=".. (上级目录)", path=parent, is_directory=True))

    return {"current_path": target, "entries": entries}


@router.put("/file-storage-path")
def update_file_storage_path(
    req: FileStoragePathRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """管理员修改文件存储路径，写入 config.yaml 并触发重新扫描。"""
    new_path = req.path.strip()
    if not new_path:
        raise HTTPException(status_code=400, detail="路径不能为空")

    # 更新 config.yaml
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        cfg["file_storage"]["root"] = new_path
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            yaml.dump(cfg, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"无法写入配置文件: {e}")

    # 触发重新扫描
    from app.database import SessionLocal
    from app.config import resolve_path
    from pathlib import Path

    new_resolved = resolve_path(new_path)
    new_resolved.mkdir(parents=True, exist_ok=True)

    db2 = SessionLocal()
    try:
        result = scan_files(db2)
    finally:
        db2.close()

    return {
        "message": "文件存储路径已更新，扫描完成",
        "path": str(new_resolved),
        "scan_result": result,
    }
