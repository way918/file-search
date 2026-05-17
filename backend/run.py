"""
后端启动脚本（支持 PyInstaller 打包）。
用法: python run.py
"""
import os
import sys
import traceback
from pathlib import Path

# 将 backend 目录加入 Python 路径
sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import uvicorn
    from app.main import app
    from app.config import SERVER_HOST, SERVER_PORT, DEBUG, IS_FROZEN
except Exception as _e:
    print(f"\n[ERROR] 启动失败，无法加载应用模块: {_e}")
    print(traceback.format_exc())
    print("\n按回车键退出...")
    input()
    sys.exit(1)

if __name__ == "__main__":
    try:
        use_reload = DEBUG and not IS_FROZEN
        uvicorn.run(
            app,
            host=SERVER_HOST,
            port=SERVER_PORT,
            reload=use_reload,
            reload_excludes=["data/*", "data/**/*"] if use_reload else None,
            log_level="info",
        )
    except KeyboardInterrupt:
        print("\n服务已停止。")
    except Exception as _e:
        print(f"\n[ERROR] 服务运行异常: {_e}")
        print(traceback.format_exc())
        print("\n按回车键退出...")
        input()
        sys.exit(1)
