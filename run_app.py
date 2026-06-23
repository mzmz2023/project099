#!/usr/bin/env python3
"""
run_app.py — 一键启动脚本 (Week 14 系统联调与工程规范)
=========================================================
功能:
  1. 环境自检 (检查必要文件、端口占用)
  2. 异步启动 FastAPI 后端服务
  3. 轮询检测端口就绪后自动打开浏览器
  4. 优雅终止 (Ctrl+C 清理子进程)

用法:
    python run_app.py                  # 标准启动
    python run_app.py --port 8080      # 指定端口
    python run_app.py --no-browser     # 不自动打开浏览器
    python run_app.py --generate-only  # 仅生成样本数据
"""
import sys
import os
import subprocess
import time
import argparse
import signal
import webbrowser
import urllib.request
import urllib.error
import logging
import atexit
from pathlib import Path

# ── 日志 ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("launcher")

# ── 常量 ────────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.resolve()
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
FRONTEND_DIR = DASHBOARD_DIR / "frontend"
DATA_DIR = PROJECT_ROOT / "data"
SERVER_SCRIPT = DASHBOARD_DIR / "server.py"
GENERATE_SCRIPT = DASHBOARD_DIR / "generate_data.py"
REQUIRED_FILES = [FRONTEND_DIR / "index.html", SERVER_SCRIPT]

# ── Banner ──────────────────────────────────────────────────────────────────
BANNER = r"""
╔══════════════════════════════════════════════════════════════╗
║    大数据分析 · 交互看板                                    ║
║    数据清洗→流式管道→LLM特征→可视化仪表盘                    ║
║    Week 14 — 系统联调与工程规范                              ║
╚══════════════════════════════════════════════════════════════╝
"""

# ── 子进程管理 ──────────────────────────────────────────────────────────────
_server_process: subprocess.Popen | None = None


def cleanup_server():
    """优雅关闭后端子进程 (atexit 注册)。"""
    global _server_process
    if _server_process and _server_process.poll() is None:
        log.info("正在关闭后端服务...")
        if sys.platform == "win32":
            _server_process.send_signal(signal.CTRL_C_EVENT)
            _server_process.terminate()
        else:
            _server_process.terminate()
        try:
            _server_process.wait(timeout=5)
            log.info("后端服务已关闭 ✓")
        except subprocess.TimeoutExpired:
            log.warning("服务未响应 SIGTERM, 执行强制终止...")
            _server_process.kill()
            _server_process.wait(timeout=3)
            log.info("后端服务已强制终止")
        _server_process = None


atexit.register(cleanup_server)


# ── 环境自检 ───────────────────────────────────────────────────────────────
def check_environment(port: int) -> bool:
    """检查环境是否满足启动条件。"""
    all_ok = True

    # 1. 检查必要文件
    log.info("检查项目文件完整性...")
    for f in REQUIRED_FILES:
        if not f.exists():
            log.error(f"  [缺失] {f}")
            all_ok = False
        else:
            log.info(f"  [OK]   {f.name}")

    if not DATA_DIR.is_dir():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        log.info(f"  [新建] 数据目录: {DATA_DIR}")

    # 2. 检查端口占用
    log.info(f"检查端口 {port} 占用情况...")
    if _is_port_in_use(port):
        log.error(f"  [占用] 端口 {port} 已被占用！请关闭占用程序或使用 --port 指定其他端口。")
        all_ok = False
    else:
        log.info(f"  [OK]   端口 {port} 可用")

    # 3. 检查 Python 环境
    log.info(f"检查 Python 环境: {sys.executable}")
    log.info(f"  Python {sys.version.split()[0]}")

    return all_ok


def _is_port_in_use(port: int) -> bool:
    """检查端口是否被占用。"""
    try:
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


# ── 生成样本数据 ───────────────────────────────────────────────────────────
def generate_sample_data():
    """生成样本数据 (文件不存在时自动执行)。"""
    reviews_file = DATA_DIR / "online_shopping_10_cats.csv"
    features_file = DATA_DIR / "batch_1000_features.csv"

    if reviews_file.exists() and features_file.exists():
        log.info("数据文件已存在，跳过生成 ✓")
        return True

    log.info("生成样本数据中...")
    try:
        sys.path.insert(0, str(DASHBOARD_DIR))
        from generate_data import ensure_data_files
        ensure_data_files(DATA_DIR)
        log.info("样本数据生成完成 ✓")
        return True
    except Exception as e:
        log.error(f"数据生成失败: {e}")
        return False


# ── 启动后端服务 ───────────────────────────────────────────────────────────
def start_server(port: int) -> subprocess.Popen | None:
    """异步启动 FastAPI 服务进程。"""
    global _server_process

    log.info(f"启动 FastAPI 后端服务 (端口 {port})...")
    env = os.environ.copy()
    env["DASHBOARD_PORT"] = str(port)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(PROJECT_ROOT)

    cmd = [
        sys.executable, "-m", "uvicorn",
        "dashboard.server:app",
        "--host", "127.0.0.1",
        "--port", str(port),
        "--reload",
    ]

    try:
        _server_process = subprocess.Popen(
            cmd,
            cwd=str(PROJECT_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0,
        )
        log.info(f"后端服务 PID: {_server_process.pid}")
        return _server_process
    except Exception as e:
        log.error(f"启动失败: {e}")
        return None


# ── 等待服务就绪 ───────────────────────────────────────────────────────────
def wait_for_server(port: int, timeout: int = 30) -> bool:
    """轮询检测后端服务是否就绪。"""
    url = f"http://127.0.0.1:{port}/api/health"
    log.info(f"等待服务就绪 (超时 {timeout}s)...")

    for i in range(timeout):
        try:
            resp = urllib.request.urlopen(url, timeout=2)
            if resp.getcode() == 200:
                log.info(f"后端服务就绪 ✓ ({i + 1}s)")
                return True
        except (urllib.error.URLError, ConnectionRefusedError, OSError):
            pass

        # 检查子进程是否还活着
        if _server_process and _server_process.poll() is not None:
            log.error("后端服务进程意外退出！")
            return False

        time.sleep(1)

    log.error(f"服务启动超时 ({timeout}s)")
    return False


# ── 启动后输出 ──────────────────────────────────────────────────────────────
def print_success_info(port: int):
    """打印启动成功信息。"""
    print()
    print("=" * 58)
    print("  ✅ 系统启动成功！")
    print()
    print(f"   前端页面:  http://127.0.0.1:{port}")
    print(f"   API 文档:  http://127.0.0.1:{port}/docs")
    print(f"   健康检查:  http://127.0.0.1:{port}/api/health")
    print()
    print("   按 Ctrl+C 优雅关闭所有服务")
    print("=" * 58)
    print()

    # ── LLM Key 提示 ────────────────────────────────────────────────────────
    if not any(os.environ.get(k) for k in
               ["SILICONFLOW_API_KEY", "DASHSCOPE_API_KEY",
                "OPENAI_API_KEY", "DEEPSEEK_API_KEY"]):
        print("  ⚠️  提示: 未检测到 LLM API Key")
        print("      大模型功能已降级为规则库模式")
        print("      设置 API Key 可启用完整功能:")
        print("      set SILICONFLOW_API_KEY=your_key")
        print()


# ── 主函数 ─────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="大数据分析交互看板 — 一键启动工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run_app.py                    # 标准启动
  python run_app.py --port 8080        # 指定端口
  python run_app.py --no-browser       # 不打开浏览器
  python run_app.py --generate-only    # 仅生成数据
        """,
    )
    parser.add_argument("--port", type=int, default=8000, help="监听端口 (默认: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    parser.add_argument("--generate-only", action="store_true", help="仅生成样本数据，不启动服务")
    parser.add_argument("--no-dep-check", action="store_true", help="跳过环境自检")

    args = parser.parse_args()

    print(BANNER)

    # ── 仅生成数据 ──────────────────────────────────────────────────────────
    if args.generate_only:
        ok = generate_sample_data()
        sys.exit(0 if ok else 1)

    # ── 环境自检 ────────────────────────────────────────────────────────────
    if not args.no_dep_check:
        if not check_environment(args.port):
            log.error("环境检查未通过，请修复后重试。")
            sys.exit(1)
        print()

    # ── 生成样本数据 ────────────────────────────────────────────────────────
    generate_sample_data()

    # ── 启动后端 ────────────────────────────────────────────────────────────
    proc = start_server(args.port)
    if not proc:
        sys.exit(1)

    # ── 等待就绪 ────────────────────────────────────────────────────────────
    if not wait_for_server(args.port):
        log.error("后端服务启动失败。")
        cleanup_server()
        sys.exit(1)

    # ── 自动打开浏览器 ──────────────────────────────────────────────────────
    if not args.no_browser:
        url = f"http://127.0.0.1:{args.port}"
        log.info("正在打开浏览器...")
        webbrowser.open(url)

    # ── 成功信息 ────────────────────────────────────────────────────────────
    print_success_info(args.port)

    # ── 保持进程存活 ────────────────────────────────────────────────────────
    try:
        # 实时输出后端日志
        while proc.poll() is None:
            if proc.stdout:
                line = proc.stdout.readline()
                if line:
                    print(line.decode("utf-8", errors="replace").rstrip())
            else:
                time.sleep(0.1)
    except KeyboardInterrupt:
        print()
        log.info("收到 Ctrl+C，正在优雅关闭...")
    finally:
        cleanup_server()
        log.info("系统已完全关闭 ✓")


if __name__ == "__main__":
    main()
