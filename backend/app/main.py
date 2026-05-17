"""
FastAPI 主应用入口。
启动时自动初始化数据库、创建默认管理员、扫描文件索引。
生产模式 (PyInstaller 打包或 DEBUG=false) 自动托管前端静态文件。
"""
import os
import sys
import logging
import traceback
import webbrowser
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import (
    SITE_NAME, SITE_SUBTITLE, SERVER_HOST, SERVER_PORT, DEBUG,
    ADMIN_USERNAME, ADMIN_PASSWORD, ADMIN_DISPLAY_NAME,
    SEARCH_TYPES, ensure_directories, get_nas_guide,
    IS_FROZEN, FRONTEND_DIR, DATABASE_PATH, CONFIG_PATH, ROOT_DIR,
)
from app.database import init_db, SessionLocal, engine
from app.models import User, SearchType, SystemSetting
from app.auth import hash_password, verify_password
from app.file_indexer import scan_files
from app.routers import (
    auth_router, search_router, search_types_router,
    settings_router, files_router, users_router,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化，关闭时清理。"""
    # 启动：确保目录 + 初始化数据库 + 种子数据
    try:
        ensure_directories()
    except Exception as e:
        logger.error(f"确保目录失败: {e}")

    try:
        init_db()
        logger.info("数据库初始化完成")
    except Exception as e:
        logger.error(f"数据库初始化失败: {e}\n{traceback.format_exc()}")

    try:
        _seed_default_data()
    except Exception as e:
        logger.error(f"种子数据创建失败: {e}\n{traceback.format_exc()}")

    # 启动自检
    _boot_diagnostics()

    # 文件扫描放到后台线程执行，避免大文件阻塞服务启动
    threading.Thread(target=_initial_file_scan, daemon=True).start()

    # 生产模式自动打开浏览器
    if _production_mode:
        try:
            threading.Timer(1.0, lambda: webbrowser.open(
                f"http://localhost:{SERVER_PORT}")).start()
        except Exception:
            pass

    # 启动 banner
    banner = f"""
╔══════════════════════════════════════════════════════════╗
║  [FILE] 文件搜索工具已启动                                ║
║  站点名称: {SITE_NAME:<44s} ║
║  访问地址: http://localhost:{SERVER_PORT:<5d}                  ║
╚══════════════════════════════════════════════════════════╝
"""
    try:
        print(banner)
    except UnicodeEncodeError:
        print(banner.encode("ascii", errors="replace").decode("ascii"))

    yield

    # 关闭时清理
    print("服务已停止。")


app = FastAPI(
    title=SITE_NAME,
    description=SITE_SUBTITLE,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if DEBUG else None,
    redoc_url=None,
)

# CORS — 允许前端开发服务器跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册 API 路由
app.include_router(auth_router.router)
app.include_router(search_router.router)
app.include_router(search_types_router.router)
app.include_router(settings_router.router)
app.include_router(files_router.router)
app.include_router(users_router.router)


@app.get("/api/health")
def health_check():
    """健康检查 + 诊断接口。"""
    diag = _collect_diagnostics()
    return {"status": "ok", "site_name": SITE_NAME, "diagnostics": diag}


@app.get("/api/diagnostics")
def diagnostics():
    """详细诊断接口，不暴露敏感信息。"""
    return _collect_diagnostics()


# ── 生产模式：托管前端静态文件 ──
_production_mode = IS_FROZEN or not DEBUG

if _production_mode and FRONTEND_DIR.exists():
    assets_dir = FRONTEND_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        """SPA 回退：仅处理非 API 路径，返回前端静态文件或 index.html"""
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        file_path = FRONTEND_DIR / full_path
        if file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(FRONTEND_DIR / "index.html"))


# ── 内部初始化函数 ───────────────────────────────────────────

def _seed_default_data():
    """初始化种子数据：管理员账号、检索类型。"""
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == ADMIN_USERNAME).first()
        if not admin:
            print(f"[INIT] 正在创建默认管理员账号 (bcrypt 哈希中，请稍候)...")
            admin = User(
                username=ADMIN_USERNAME,
                password_hash=hash_password(ADMIN_PASSWORD),
                display_name=ADMIN_DISPLAY_NAME,
                role="admin",
                is_active=True,
            )
            db.add(admin)
            db.commit()
            print(f"[INIT] 已创建默认管理员: {ADMIN_USERNAME}")
        else:
            # 管理员已存在，但检查密码是否可用（防止旧版本损坏数据）
            try:
                if not verify_password(ADMIN_PASSWORD, admin.password_hash):
                    print("[INIT] [修复] 管理员密码异常，正在重新生成...")
                    admin.password_hash = hash_password(ADMIN_PASSWORD)
                    db.commit()
                    print("[INIT] [修复] 管理员密码已更新")
            except Exception:
                print("[INIT] [修复] 管理员密码验证异常，正在重新生成...")
                admin.password_hash = hash_password(ADMIN_PASSWORD)
                db.commit()
                print("[INIT] [修复] 管理员密码已更新")

        existing_types = {t.name for t in db.query(SearchType).all()}
        for i, type_name in enumerate(SEARCH_TYPES):
            if type_name not in existing_types:
                st = SearchType(name=type_name, sort_order=i)
                db.add(st)
                print(f"[INIT] 已创建检索类型: {type_name}")
        db.commit()
    finally:
        db.close()


def _initial_file_scan():
    """启动时执行一次文件扫描。"""
    db = SessionLocal()
    try:
        result = scan_files(db)
        print(f"[INIT] 文件扫描完成: 新增 {result.get('added', 0)}, "
              f"更新 {result.get('updated', 0)}, 移除 {result.get('removed', 0)}")
        if "error" in result:
            print(f"[WARN] 文件扫描: {result['error']}")
    except Exception as e:
        print(f"[WARN] 文件扫描出错: {e}")
    finally:
        db.close()


def _boot_diagnostics():
    """启动时自检：验证 bcrypt 可用、管理员账号存在。"""
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == ADMIN_USERNAME).first()
        if not admin:
            print("[BOOT] [WARN] 管理员账号不存在！登录将失败。")
            return
        try:
            if verify_password(ADMIN_PASSWORD, admin.password_hash):
                print(f"[BOOT] [OK] 管理员账号正常 ({ADMIN_USERNAME})")
            else:
                print("[BOOT] [WARN] 管理员密码验证失败！请检查 bcrypt 后端。")
        except Exception as e:
            print(f"[BOOT] [WARN] 密码验证异常: {e}")
    except Exception as e:
        print(f"[BOOT] [WARN] 数据库查询失败: {e}")
    finally:
        db.close()


def _collect_diagnostics() -> dict:
    """收集诊断信息（不泄露密码等敏感数据）。"""
    info = {
        "frozen": IS_FROZEN,
        "debug": DEBUG,
        "root_dir": str(ROOT_DIR),
        "config_exists": CONFIG_PATH.exists(),
        "db_path": str(DATABASE_PATH),
        "db_exists": DATABASE_PATH.exists(),
        "frontend_dir_exists": FRONTEND_DIR.exists() if FRONTEND_DIR else False,
    }
    # 测试 bcrypt
    try:
        test_hash = hash_password("__diag_test__")
        if verify_password("__diag_test__", test_hash):
            info["bcrypt"] = "ok"
        else:
            info["bcrypt"] = "verify_failed"
    except Exception as e:
        info["bcrypt"] = f"error: {e}"

    # 数据库连接测试
    try:
        db = SessionLocal()
        admin_count = db.query(User).filter(User.role == "admin").count()
        user_count = db.query(User).count()
        db.close()
        info["db_connect"] = "ok"
        info["admin_count"] = admin_count
        info["user_count"] = user_count
    except Exception as e:
        info["db_connect"] = f"error: {e}"

    return info
