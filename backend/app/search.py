"""
搜索模块 — 基于 Whoosh 的全文检索 + 数据库元信息过滤。
支持：关键词、检索类型、日期范围、文件格式等高级筛选。
"""
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.file_indexer import get_whoosh_index
from app.models import FileIndex

from whoosh.qparser import MultifieldParser, OrGroup

# Whoosh 默认按相关度(relevance score)降序排列，无需额外指定 sortedby 参数。
# 如需要自定义排序字段，可使用 whoosh.sorting.FieldFacet("fieldname")。


def search_files(
    db: Session,
    keyword: str = "",
    search_type_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    file_ext: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "relevance",
) -> dict:
    """
    执行搜索并返回分页结果。
    先用 Whoosh 进行全文/文件名搜索获取匹配的 doc_id，
    再联合数据库元信息进行过滤。
    """
    idx = get_whoosh_index()

    with idx.searcher() as searcher:
        # 构建 Whoosh 查询 — 仅搜索文件名
        if keyword.strip():
            parser = MultifieldParser(
                ["filename"],
                schema=idx.schema,
                group=OrGroup,
            )
            # 对关键词做 jieba 分词后拼接，提升中文检索召回率
            import jieba
            tokenized = " ".join(jieba.lcut(keyword.strip()))
            query_str = f"{keyword} {tokenized}"
            try:
                query = parser.parse(query_str)
            except Exception:
                query = parser.parse(keyword)
        else:
            # 无关键词：匹配所有
            from whoosh.query import Every
            query = Every()

        # 执行 Whoosh 搜索，按相关度排序，limit=None 返回全部匹配结果
        whoosh_results = searcher.search(query, limit=None)

        if not whoosh_results:
            return {"items": [], "total": 0, "page": page, "page_size": page_size}

        # 保存 Whoosh 相关度排序（doc_id → 排名）
        whoosh_rank = {int(r["doc_id"]): i for i, r in enumerate(whoosh_results)}
        match_doc_ids = set(whoosh_rank.keys())

    # 数据库查询 — 联合过滤条件
    db_query = db.query(FileIndex).filter(
        and_(
            FileIndex.id.in_(match_doc_ids),
            FileIndex.exists == True,
        )
    )

    if search_type_id is not None:
        db_query = db_query.filter(FileIndex.search_type_id == search_type_id)

    if file_ext:
        db_query = db_query.filter(FileIndex.file_ext == file_ext.lower().lstrip("."))

    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from)
            db_query = db_query.filter(FileIndex.file_mtime >= dt_from.timestamp())
        except ValueError:
            pass

    if date_to:
        try:
            dt_to = datetime.fromisoformat(date_to)
            db_query = db_query.filter(FileIndex.file_mtime <= dt_to.timestamp())
        except ValueError:
            pass

    # 获取所有匹配的 DB 结果
    all_matched = db_query.all()

    # 按指定字段排序
    if sort_by == "date_desc":
        all_matched.sort(key=lambda f: f.file_mtime or 0, reverse=True)
    elif sort_by == "date_asc":
        all_matched.sort(key=lambda f: f.file_mtime or 0)
    elif sort_by == "filename":
        all_matched.sort(key=lambda f: f.filename.lower())
    elif sort_by == "size":
        all_matched.sort(key=lambda f: f.file_size or 0, reverse=True)
    else:
        # relevance — 按 Whoosh 相关度排序（最匹配的置顶）
        all_matched.sort(key=lambda f: whoosh_rank.get(f.id, 999999))

    total = len(all_matched)

    # 分页
    start = (page - 1) * page_size
    paged = all_matched[start:start + page_size]

    # 构建返回结果
    items = []
    for f in paged:
        items.append({
            "id": f.id,
            "filename": f.filename,
            "relative_path": f.relative_path,
            "file_ext": f.file_ext,
            "file_size": f.file_size,
            "file_size_display": _format_size(f.file_size),
            "file_mtime": datetime.fromtimestamp(f.file_mtime).strftime("%Y-%m-%d %H:%M")
                if f.file_mtime else "",
            "search_type_id": f.search_type_id,
            "search_type_name": f.search_type.name if f.search_type else "未分类",
            "custom_tags": f.custom_tags,
            "summary": f.summary,
            "indexed_at": f.indexed_at.strftime("%Y-%m-%d %H:%M") if f.indexed_at else "",
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


def _format_size(size_bytes: int) -> str:
    """格式化文件大小为可读字符串。"""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"
