"""
文件扫描与索引模块。
- 使用 whoosh 构建全文索引
- jieba 提供中文分词支持
- 支持 docx, xlsx, pptx, pdf, txt 等多种格式
- 增量扫描：对比文件修改时间，仅更新有变化的文件

【Bug 1 修复】rebuild_whoosh_index 中 whoosh.writing.CLEAR 不存在，
改为删除索引目录后重建。
【Bug 2 修复】JiebaTokenizer 改用 jieba.tokenize() 获取准确字符偏移，
移除无效的 Token.mode 赋值。
【Bug 3 修复】单文件解析异常时返回空字符串，避免中断整个扫描流程。
"""
import os
import shutil
import threading
import traceback
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.config import (
    FILE_STORAGE_PATH, INDEX_PATH, SUPPORTED_FORMATS,
    MAX_FILE_SIZE_MB, ENCODING_FALLBACKS,
)
from app.models import FileIndex, SearchType

# ── 文件内容提取 ──────────────────────────────────────────────

def _extract_text(file_path: Path) -> str:
    """根据文件后缀提取文本内容，用于全文索引。"""
    ext = file_path.suffix.lower().lstrip(".")

    if ext not in SUPPORTED_FORMATS:
        return ""

    size_mb = file_path.stat().st_size / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        return ""  # 过大文件跳过内容索引，仅索引文件名

    try:
        if ext in ("txt", "md", "csv", "py", "java", "js", "ts",
                    "html", "css", "xml", "json", "yaml", "yml"):
            return _read_text_file(file_path)

        if ext == "pdf":
            return _extract_pdf(file_path)

        if ext == "docx":
            return _extract_docx(file_path)

        if ext == "doc":
            return ""  # 旧版 doc 不支持，仅索引文件名

        if ext in ("xlsx", "xls"):
            return _extract_excel(file_path)

        if ext == "pptx":
            return _extract_pptx(file_path)

    except Exception:
        return ""  # 【Bug 2 修复】单文件解析失败不影响整体扫描

    return ""


def _read_text_file(path: Path) -> str:
    """尝试多种编码读取文本文件。"""
    for enc in ENCODING_FALLBACKS:
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read(50000)  # 最多读 50000 字符
        except (UnicodeDecodeError, UnicodeError):
            continue
    # 最后尝试忽略错误
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(50000)
    except Exception:
        return ""


def _extract_pdf(path: Path) -> str:
    """使用 PyMuPDF 提取 PDF 文本。"""
    try:
        import fitz  # pymupdf
        doc = fitz.open(str(path))
        text_parts = []
        for page in doc:
            text_parts.append(page.get_text())
        doc.close()
        return "\n".join(text_parts)[:50000]
    except Exception:
        return ""


def _extract_docx(path: Path) -> str:
    """使用 python-docx 提取 Word 文本。"""
    try:
        from docx import Document
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n".join(parts)[:50000]
    except Exception:
        return ""


def _extract_excel(path: Path) -> str:
    """使用 openpyxl 提取 Excel 文本。"""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        parts = []
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for row in ws.iter_rows(values_only=True):
                row_text = " ".join(str(c) for c in row if c is not None)
                if row_text.strip():
                    parts.append(row_text)
        wb.close()
        return "\n".join(parts)[:50000]
    except Exception:
        return ""


def _extract_pptx(path: Path) -> str:
    """使用 python-pptx 提取 PPT 文本。"""
    try:
        from pptx import Presentation
        prs = Presentation(str(path))
        parts = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for p in shape.text_frame.paragraphs:
                        if p.text.strip():
                            parts.append(p.text)
        return "\n".join(parts)[:50000]
    except Exception:
        return ""


# ── Whoosh 索引 ──────────────────────────────────────────────

from whoosh import index
from whoosh.fields import Schema, TEXT, STORED, NUMERIC
from whoosh.analysis import Tokenizer, Token
import jieba


class JiebaTokenizer(Tokenizer):
    """jieba 中文分词器 for Whoosh。

    【Bug 2 修复】使用 jieba.tokenize() 替代 jieba.lcut()，
    以获取每个词在原文中的准确 (start, end) 字符偏移；
    移除无效的 Token.mode 属性赋值。
    """

    def __call__(self, value, positions=False, chars=False,
                 keeporiginal=False, removestops=True,
                 start_pos=0, start_char=0, mode='', **kwargs):
        # jieba.tokenize() 返回 (word, start, end) 元组
        for pos, (word, w_start, w_end) in enumerate(jieba.tokenize(value)):
            word = word.strip()
            if not word:
                continue
            t = Token()
            t.text = word
            t.boost = 1.0
            # 位置信息基于原始字符串中的偏移
            t.pos = start_pos + pos
            if positions:
                t.pos = start_pos + pos
            if chars:
                t.startchar = start_char + w_start
                t.endchar = start_char + w_end
            yield t


# Whoosh 分析器
analyzer = JiebaTokenizer()

# Whoosh Schema
WHOOSH_SCHEMA = Schema(
    doc_id=NUMERIC(stored=True, unique=True),
    filename=TEXT(stored=True, analyzer=analyzer),
    content=TEXT(stored=False, analyzer=analyzer),
    tags=TEXT(stored=True, analyzer=analyzer),
    relative_path=STORED(),
    file_ext=STORED(),
    file_size=NUMERIC(stored=True),
    file_mtime=NUMERIC(stored=True),
)


_whoosh_index: Optional[index.Index] = None
_whoosh_lock = threading.Lock()


def _close_index():
    """安全关闭当前 Whoosh 索引。"""
    global _whoosh_index
    if _whoosh_index is not None:
        try:
            _whoosh_index.close()
        except Exception:
            pass
        _whoosh_index = None


def get_whoosh_index() -> Optional[index.Index]:
    """获取或创建 Whoosh 索引实例（线程安全）。"""
    global _whoosh_index
    if _whoosh_index is not None:
        return _whoosh_index

    with _whoosh_lock:
        if _whoosh_index is not None:
            return _whoosh_index
        INDEX_PATH.mkdir(parents=True, exist_ok=True)
        if index.exists_in(str(INDEX_PATH)):
            try:
                _whoosh_index = index.open_dir(str(INDEX_PATH))
            except Exception:
                # 索引损坏，删除后重建
                _close_index()
                shutil.rmtree(str(INDEX_PATH), ignore_errors=True)
                INDEX_PATH.mkdir(parents=True, exist_ok=True)
                _whoosh_index = index.create_in(str(INDEX_PATH), WHOOSH_SCHEMA)
        else:
            _whoosh_index = index.create_in(str(INDEX_PATH), WHOOSH_SCHEMA)
        return _whoosh_index


def rebuild_whoosh_index(db: Session):
    """全量重建 Whoosh 索引（从数据库 FileIndex 表）。

    在临时目录构建新索引，构建期间不阻塞搜索；
    构建完成后原子替换，最小化索引不可用窗口。
    """
    global _whoosh_index

    idx_dir = str(INDEX_PATH)
    tmp_dir = idx_dir + ".rebuild"

    # 清理可能残留的临时目录
    if os.path.exists(tmp_dir):
        shutil.rmtree(tmp_dir, ignore_errors=True)

    # 在临时目录构建新索引（不持锁，搜索仍使用旧索引）
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_index = index.create_in(tmp_dir, WHOOSH_SCHEMA)
    writer = tmp_index.writer()
    files = db.query(FileIndex).filter(FileIndex.exists == True).all()
    for f in files:
        _add_to_whoosh_writer(writer, f)
    writer.commit()
    tmp_index.close()

    # 原子替换：持锁时间极短
    with _whoosh_lock:
        _close_index()
        if os.path.exists(idx_dir):
            shutil.rmtree(idx_dir, ignore_errors=True)
        os.rename(tmp_dir, idx_dir)
        _whoosh_index = index.open_dir(idx_dir)


def _add_to_whoosh_writer(writer, file_record: FileIndex):
    """向 whoosh writer 添加一条文档记录。"""
    tags_str = file_record.custom_tags or ""
    full_path = FILE_STORAGE_PATH / file_record.relative_path
    content = _extract_text(full_path) if full_path.exists() else ""

    writer.add_document(
        doc_id=file_record.id,
        filename=file_record.filename,
        content=content,
        tags=tags_str,
        relative_path=file_record.relative_path,
        file_ext=file_record.file_ext,
        file_size=file_record.file_size,
        file_mtime=file_record.file_mtime,
    )


def add_to_index(file_record: FileIndex):
    """添加单条记录到 Whoosh 索引。"""
    try:
        idx = get_whoosh_index()
        writer = idx.writer()
        _add_to_whoosh_writer(writer, file_record)
        writer.commit()
    except Exception as e:
        print(f"[WARN] 添加索引失败 (id={file_record.id}, file={file_record.relative_path}): {e}")
        traceback.print_exc()


def remove_from_index(doc_id: int):
    """从 Whoosh 索引删除指定文档。"""
    try:
        idx = get_whoosh_index()
        writer = idx.writer()
        writer.delete_by_term("doc_id", str(doc_id))
        writer.commit()
    except Exception as e:
        print(f"[WARN] 删除索引失败 (doc_id={doc_id}): {e}")
        traceback.print_exc()


# ── 文件扫描 ──────────────────────────────────────────────────

_scan_lock = threading.Lock()

# 自动归类规则：文件名包含关键字 → 检索类型名称
AUTO_CATEGORY_RULES = {
    "规范标准": ["规范", "标准", "规程", "准则"],
    "案例汇编": ["案例", "判例", "实例"],
    "技术文档": ["技术", "方案", "设计", "说明", "指南", "手册"],
    "规章制度": ["制度", "规章", "规定", "办法", "条例", "办法"],
    "培训资料": ["培训", "教程", "学习", "课件", "讲义"],
    "合同协议": ["合同", "协议", "签约", "条款"],
}


def _auto_categorize(filename: str, db: Session) -> Optional[int]:
    """根据文件名关键字自动归类，返回匹配的 search_type_id，未匹配返回 None。"""
    from app.models import SearchType

    # 缓存类型名→ID映射
    if not hasattr(_auto_categorize, "_cache"):
        types = db.query(SearchType).all()
        _auto_categorize._cache = {t.name: t.id for t in types}

    for type_name, keywords in AUTO_CATEGORY_RULES.items():
        for kw in keywords:
            if kw in filename:
                return _auto_categorize._cache.get(type_name)
    return None


def scan_files(db: Session) -> dict:
    """
    扫描文件存储目录，增量更新数据库与索引。
    使用扫描锁防止并发扫描冲突；批量写入 Whoosh 索引提升性能。
    返回: {'added': N, 'updated': N, 'removed': N}
    """
    if not FILE_STORAGE_PATH.exists():
        return {"added": 0, "updated": 0, "removed": 0, "error": "扫描目录不存在"}

    acquired = _scan_lock.acquire(blocking=False)
    if not acquired:
        return {"added": 0, "updated": 0, "removed": 0, "error": "已有扫描任务正在运行，请稍后再试"}

    try:
        existing = {
            f.relative_path: f
            for f in db.query(FileIndex).all()
        }

        scanned_paths = set()
        added, updated, removed = 0, 0, 0

        # 收集需要更新索引的文件，最后批量提交
        files_to_index = []      # (FileIndex, is_update) — is_update 表示是否需要先删除旧索引
        files_to_delete = []     # doc_id 列表

        for root, dirs, files in os.walk(str(FILE_STORAGE_PATH)):
            for fname in files:
                full_path = Path(root) / fname
                rel_path = str(full_path.relative_to(FILE_STORAGE_PATH))
                scanned_paths.add(rel_path)

                ext = full_path.suffix.lower().lstrip(".")
                if ext not in SUPPORTED_FORMATS:
                    continue

                file_stat = full_path.stat()
                file_size = file_stat.st_size
                file_mtime = file_stat.st_mtime

                if rel_path in existing:
                    record = existing[rel_path]
                    # 自动归类：已有文件但未分类的，根据文件名补充分类
                    need_reindex = False
                    if record.search_type_id is None:
                        auto_type_id = _auto_categorize(fname, db)
                        if auto_type_id is not None:
                            record.search_type_id = auto_type_id
                            need_reindex = True

                    if abs(record.file_mtime - file_mtime) < 0.1:
                        if not record.exists:
                            record.exists = True
                            need_reindex = True
                        if need_reindex:
                            db.commit()
                            files_to_index.append((record, True))
                            updated += 1
                        continue
                    # 文件有更新
                    record.filename = fname
                    record.file_ext = ext
                    record.file_size = file_size
                    record.file_mtime = file_mtime
                    record.exists = True
                    record.summary = _generate_summary(full_path)
                    if record.search_type_id is None:
                        record.search_type_id = _auto_categorize(fname, db)
                    db.commit()
                    files_to_index.append((record, True))
                    updated += 1
                else:
                    # 新文件 — 使用 try/except 处理 UNIQUE 约束冲突
                    record = FileIndex(
                        relative_path=rel_path,
                        filename=fname,
                        file_ext=ext,
                        file_size=file_size,
                        file_mtime=file_mtime,
                        summary=_generate_summary(full_path),
                        search_type_id=_auto_categorize(fname, db),
                        exists=True,
                    )
                    db.add(record)
                    try:
                        db.commit()
                        db.refresh(record)
                        files_to_index.append((record, False))
                        added += 1
                    except Exception:
                        db.rollback()
                        # 可能被并发扫描抢先插入，回退后从数据库查询
                        existing_record = db.query(FileIndex).filter(
                            FileIndex.relative_path == rel_path
                        ).first()
                        if existing_record:
                            existing_record.filename = fname
                            existing_record.file_ext = ext
                            existing_record.file_size = file_size
                            existing_record.file_mtime = file_mtime
                            existing_record.exists = True
                            existing_record.summary = _generate_summary(full_path)
                            db.commit()
                            files_to_index.append((existing_record, True))
                            updated += 1

        # 标记已删除的文件
        for rel_path, record in existing.items():
            if rel_path not in scanned_paths and record.exists:
                record.exists = False
                db.commit()
                files_to_delete.append(record.id)
                removed += 1

        # ── 批量写入 Whoosh 索引 ──
        # 如果索引为空（刚被清理或重建），将所有存在文件加入索引
        try:
            idx = get_whoosh_index()
            with idx.searcher() as s:
                if s.doc_count() == 0:
                    # 索引为空，将所有 exist=True 的文件加入
                    all_existing = [f for f in db.query(FileIndex).filter(
                        FileIndex.exists == True
                    ).all() if f.relative_path in existing]
                    for f_record in all_existing:
                        if not any(fr[0].id == f_record.id for fr in files_to_index):
                            files_to_index.append((f_record, False))
        except Exception:
            pass

        if files_to_index or files_to_delete:
            try:
                idx = get_whoosh_index()
                writer = idx.writer()

                for doc_id in files_to_delete:
                    writer.delete_by_term("doc_id", str(doc_id))

                for file_record, is_update in files_to_index:
                    if is_update:
                        writer.delete_by_term("doc_id", str(file_record.id))
                    _add_to_whoosh_writer(writer, file_record)

                writer.commit()
            except Exception as e:
                print(f"[WARN] 批量索引写入失败: {e}")
                traceback.print_exc()

        return {"added": added, "updated": updated, "removed": removed}

    except Exception as e:
        print(f"[WARN] 文件扫描出错: {e}")
        traceback.print_exc()
        return {"added": 0, "updated": 0, "removed": 0, "error": str(e)}
    finally:
        _scan_lock.release()


def _generate_summary(file_path: Path) -> str:
    """生成文件内容摘要（前 200 字）。"""
    text = _extract_text(file_path)
    if not text:
        return ""
    clean = " ".join(text.split())[:200]
    return clean


def _update_whoosh_document(file_record: FileIndex):
    """更新 Whoosh 索引中的一条文档。"""
    remove_from_index(file_record.id)
    add_to_index(file_record)
