"""
认证模块 — JWT 签发/验证 + 密码哈希。
"""
import logging
import os
import sys
from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import SECRET_KEY, ALGORITHM, TOKEN_EXPIRE_MINUTES
from app.database import get_db
from app.models import User

logger = logging.getLogger("auth")

# 密码哈希上下文 — 优先使用 bcrypt 库，失败则回退到 passlib 内置纯 Python 实现
# 说明：PyInstaller 冻结环境中 bcrypt C 扩展可能因缺少 MSVC 运行时 DLL 而无法工作，
# 此时需要删除 sys.modules 中的 bcrypt，强制 passlib 使用其纯 Python 内置实现。
try:
    import bcrypt as _bcrypt_pkg
    _bcrypt_pkg.hashpw(b"test", _bcrypt_pkg.gensalt(rounds=4))
    logger.info("bcrypt 后端: C 扩展 (bcrypt 库)")
except Exception:
    _mods_to_remove = [m for m in sys.modules if m == "bcrypt" or m.startswith("bcrypt.")]
    for _mod in _mods_to_remove:
        del sys.modules[_mod]
    logger.warning("bcrypt C 扩展不可用（常见于目标机器缺少 MSVC 运行时），"
                   "已回退到 passlib 内置纯 Python 实现")

# 启用 passlib 内置纯 Python bcrypt 后端（冻结环境无 C 扩展时必须）
os.environ.setdefault("PASSLIB_BUILTIN_BCRYPT", "1")

# 内置纯 Python bcrypt 较慢，将默认轮数从 12 降至 6 以加快启动速度
# 12 轮 = 4096 次迭代（~60 秒），6 轮 = 64 次迭代（~1 秒）
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=6)

# OAuth2 令牌提取方案
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(password: str) -> str:
    """对明文密码进行哈希。"""
    try:
        return pwd_context.hash(password)
    except Exception as e:
        logger.error(f"密码哈希失败: {e}")
        raise RuntimeError(f"密码哈希失败: {e}") from e


def verify_password(plain: str, hashed: str) -> bool:
    """验证密码，异常时返回 False。"""
    try:
        return pwd_context.verify(plain, hashed)
    except Exception as e:
        logger.error(f"密码验证异常: {e}")
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """签发 JWT 令牌。"""
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """从请求的 JWT 中解析当前登录用户。"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无法验证凭证",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    if user is None or not user.is_active:
        raise credentials_exception
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """权限验证：仅管理员可调用。"""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要管理员权限",
        )
    return current_user
