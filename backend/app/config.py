"""
配置读取模块 — 从 config.yaml 加载所有配置项。
修复说明 (Bug 1)：添加了路径校验逻辑，确保 data/files 和 index 目录在启动时存在，
否则 whoosh 索引创建会因目录不存在而报 PermissionError/FileNotFoundError。

PyInstaller 支持：打包为 exe 后，根目录为 exe 所在目录，
config.yaml 和 data/ 文件夹与 exe 放在一起即可。
"""
import os
import sys
import yaml
from pathlib import Path
from typing import List


IS_FROZEN = getattr(sys, 'frozen', False)

if IS_FROZEN:
    # PyInstaller 打包后：exe 所在目录作为项目根目录
    ROOT_DIR = Path(os.path.dirname(sys.executable)).resolve()
else:
    ROOT_DIR = Path(__file__).resolve().parent.parent.parent

CONFIG_PATH = ROOT_DIR / "config.yaml"

# PyInstaller 打包时，前端静态文件在 sys._MEIPASS 中
if IS_FROZEN:
    _base = Path(getattr(sys, '_MEIPASS', str(ROOT_DIR)))
    FRONTEND_DIR = _base / "frontend"
else:
    FRONTEND_DIR = ROOT_DIR / "frontend" / "dist"


def _load_config() -> dict:
    """加载 YAML 配置文件，不存在则抛出异常。"""
    if not CONFIG_PATH.exists():
        msg = (
            f"\n{'='*60}\n"
            f"  错误：配置文件不存在！\n"
            f"  路径: {CONFIG_PATH}\n"
            f"  请确保 config.yaml 与程序放在同一目录下。\n"
            f"{'='*60}\n"
        )
        raise FileNotFoundError(msg)
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


_cfg = _load_config()


# ---- 站点 ----
SITE_NAME: str = _cfg["site"]["name"]
SITE_SUBTITLE: str = _cfg["site"]["subtitle"]

# ---- 服务 ----
SERVER_HOST: str = _cfg["server"]["host"]
SERVER_PORT: int = _cfg["server"]["port"]
DEBUG: bool = _cfg["server"]["debug"]

# ---- 数据库 ----
DATABASE_URL: str = _cfg["database"]["url"]

# ---- JWT ----
SECRET_KEY: str = _cfg["auth"]["secret_key"]
ALGORITHM: str = _cfg["auth"]["algorithm"]
TOKEN_EXPIRE_MINUTES: int = _cfg["auth"]["token_expire_minutes"]

# ---- 管理员 ----
ADMIN_USERNAME: str = _cfg["admin"]["username"]
ADMIN_PASSWORD: str = _cfg["admin"]["password"]
ADMIN_DISPLAY_NAME: str = _cfg["admin"]["display_name"]

# ---- 文件存储 ----
FILE_STORAGE_ROOT: str = _cfg["file_storage"]["root"]
INDEX_DIR: str = _cfg["file_storage"]["index_dir"]
SUPPORTED_FORMATS: List[str] = [
    f.strip().lower()
    for f in _cfg["file_storage"]["supported_formats"].split(",")
    if f.strip()
]
MAX_FILE_SIZE_MB: int = _cfg["file_storage"]["max_file_size_mb"]
ENCODING_FALLBACKS: List[str] = [
    e.strip()
    for e in _cfg["file_storage"]["encoding_fallbacks"].split(",")
    if e.strip()
]

# ---- 检索类型 ----
SEARCH_TYPES: List[str] = _cfg["search_types"]

# ---- 解析为绝对路径 ----
def resolve_path(path: str) -> Path:
    """将配置中的相对路径转为基于项目根目录的绝对路径。"""
    p = Path(path)
    if p.is_absolute():
        return p
    return (ROOT_DIR / p).resolve()


FILE_STORAGE_PATH: Path = resolve_path(FILE_STORAGE_ROOT)
INDEX_PATH: Path = resolve_path(INDEX_DIR)
DATABASE_PATH: Path = resolve_path(DATABASE_URL.replace("sqlite:///", "").strip())


def ensure_directories():
    """【Bug 1 修复】确保必需目录存在，避免启动时报目录不存在错误。"""
    for path, name in [
        (FILE_STORAGE_PATH, "文件存储"),
        (INDEX_PATH, "索引"),
    ]:
        try:
            path.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            print(f"[WARN] 无法创建{name}目录 {path}: {e}")


def get_nas_guide() -> str:
    """返回 NAS 迁移提示信息。"""
    return f"""
    ╔══════════════════════════════════════════════════════════╗
    ║  ★★★ NAS 迁移指南 ★★★                                   ║
    ║  当前文件存储路径: {str(FILE_STORAGE_PATH):<40s} ║
    ║                                                        ║
    ║  要切换到 NAS，请修改 config.yaml 中:                     ║
    ║    file_storage.root                                    ║
    ║                                                        ║
    ║  Linux 示例: /mnt/nas/department_docs                    ║
    ║  Windows 示例: \\\\\\\\192.168.1.100\\\\share              ║
    ║                                                        ║
    ║  修改后重启服务即可，系统将自动重新索引文件。             ║
    ╚══════════════════════════════════════════════════════════╝
    """
