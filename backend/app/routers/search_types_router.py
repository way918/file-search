"""
检索类型 CRUD API — 管理员可增删改，所有用户可查看。
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.models import SearchType, FileIndex
from app.auth import get_current_user, require_admin
from app.models import User

router = APIRouter(prefix="/api/search-types", tags=["检索类型"])


class SearchTypeCreate(BaseModel):
    name: str
    sort_order: int = 0


class SearchTypeUpdate(BaseModel):
    name: str
    sort_order: int = 0


class SearchTypeOut(BaseModel):
    id: int
    name: str
    sort_order: int
    file_count: int = 0


@router.get("", response_model=list[SearchTypeOut])
def list_search_types(db: Session = Depends(get_db)):
    """获取所有检索类型（含文件数量）。"""
    types = db.query(SearchType).order_by(SearchType.sort_order).all()
    result = []
    for t in types:
        count = db.query(FileIndex).filter(
            FileIndex.search_type_id == t.id,
            FileIndex.exists == True,
        ).count()
        result.append(SearchTypeOut(
            id=t.id,
            name=t.name,
            sort_order=t.sort_order,
            file_count=count,
        ))
    return result


@router.post("", response_model=SearchTypeOut)
def create_search_type(
    req: SearchTypeCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """管理员新建检索类型。"""
    existing = db.query(SearchType).filter(SearchType.name == req.name).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该类型名称已存在",
        )
    st = SearchType(name=req.name, sort_order=req.sort_order)
    db.add(st)
    db.commit()
    db.refresh(st)
    return SearchTypeOut(id=st.id, name=st.name, sort_order=st.sort_order, file_count=0)


@router.put("/{type_id}", response_model=SearchTypeOut)
def update_search_type(
    type_id: int,
    req: SearchTypeUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """管理员修改检索类型。"""
    st = db.query(SearchType).filter(SearchType.id == type_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="检索类型不存在")
    st.name = req.name
    st.sort_order = req.sort_order
    db.commit()
    db.refresh(st)
    count = db.query(FileIndex).filter(
        FileIndex.search_type_id == st.id,
        FileIndex.exists == True,
    ).count()
    return SearchTypeOut(id=st.id, name=st.name, sort_order=st.sort_order, file_count=count)


@router.delete("/{type_id}")
def delete_search_type(
    type_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """管理员删除检索类型。关联的文件将被设为未分类。"""
    st = db.query(SearchType).filter(SearchType.id == type_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="检索类型不存在")
    # 解除关联
    db.query(FileIndex).filter(FileIndex.search_type_id == type_id).update(
        {FileIndex.search_type_id: None}
    )
    db.delete(st)
    db.commit()
    return {"message": "删除成功"}
