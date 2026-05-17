"""
数据库模型定义。
包含三张核心表：用户表、检索类型表、文件索引表。
"""
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean, Float, ForeignKey
)
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    """用户表 — 管理员与普通用户。"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(256), nullable=False)
    display_name = Column(String(128), nullable=False, default="")
    role = Column(String(16), nullable=False, default="user")  # 'admin' 或 'user'
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SearchType(Base):
    """检索类型表 — 如"规范""案例"等，可动态增删改。"""
    __tablename__ = "search_types"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), unique=True, nullable=False)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class FileIndex(Base):
    """文件索引表 — 扫描目录后建立的元数据索引。
    全文内容存储在 whoosh 索引中，此表存储文件的元信息。
    """
    __tablename__ = "file_index"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # 相对路径 (相对于 file_storage.root)
    relative_path = Column(String(1024), nullable=False, unique=True, index=True)
    # 文件名
    filename = Column(String(512), nullable=False)
    # 文件后缀 (小写)
    file_ext = Column(String(32), nullable=False)
    # 文件大小 (字节)
    file_size = Column(Integer, default=0)
    # 文件修改时间
    file_mtime = Column(Float, default=0.0)
    # 检索类型 (外键关联 search_types)
    search_type_id = Column(Integer, ForeignKey("search_types.id"), nullable=True)
    # 用户自定义标签 (逗号分隔)
    custom_tags = Column(String(512), default="")
    # 内容摘要 (前 200 字)
    summary = Column(Text, default="")
    # 索引时间
    indexed_at = Column(DateTime, default=datetime.utcnow)
    # 文件是否仍然存在
    exists = Column(Boolean, default=True)

    search_type = relationship("SearchType", lazy="joined")


class SystemSetting(Base):
    """系统设置键值表 — 用于运行时修改站点名称等。"""
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(String(128), unique=True, nullable=False)
    value = Column(Text, default="")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
