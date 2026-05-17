"""
搜索 API — 关键词搜索 + 高级筛选。
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.auth import get_current_user
from app.search import search_files

router = APIRouter(prefix="/api/search", tags=["搜索"])


@router.get("")
def search(
    keyword: str = Query(default="", description="搜索关键词"),
    search_type_id: Optional[int] = Query(default=None, description="检索类型 ID"),
    date_from: Optional[str] = Query(default=None, description="开始日期 YYYY-MM-DD"),
    date_to: Optional[str] = Query(default=None, description="结束日期 YYYY-MM-DD"),
    file_ext: Optional[str] = Query(default=None, description="文件格式"),
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量"),
    sort_by: str = Query(default="relevance", description="排序方式: relevance/date_desc/date_asc/filename/size"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """文件搜索接口，支持关键词、类型、日期、格式过滤及排序。"""
    return search_files(
        db=db,
        keyword=keyword,
        search_type_id=search_type_id,
        date_from=date_from,
        date_to=date_to,
        file_ext=file_ext,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
    )
