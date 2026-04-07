"""
MCP 伺服器啟動器 (增強版)
==========================
提供圖形化介面與命令列啟動 MCP 伺服器。
包含系統自檢、錯誤報告與錯誤報告存放區。

Usage:
    python launcher.py          # GUI 模式
    python launcher.py --cli    # 命令列模式
"""

###
# [Imports]
###
# 核心依賴
import argparse
import importlib
import inspect
import json
import os
import subprocess
import sys
import threading
import traceback
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from pathlib import Path
from datetime import datetime
from typing import Any

# --- L5 Extensions ---
from src.ui.l5_tabs import CognitiveTab, SmartCycleTab
from src.ui.runtime_editor import RuntimeTab

# Server Import (for Unified Entry Point)
from src.server import run_server_stdio, run_test_mode
from src.storage import PROJECT_ROOT, get_log_dir
from src.schemas.launcher import ErrorReportModel

###
# [Constants & Config]
###
# 路徑配置

###
# [Module Constants]
###
ERROR_REPORTS_DIR = get_log_dir("error_reports")
VERSION = "3.3.1"

###
# [Helper Classes]
###

# 為了向後相容，保留 ErrorReport 別名
class ErrorReport(ErrorReportModel):
    """
    錯誤報告資料結構 (Pydantic 版本)。
    """
    def to_dict(self) -> dict:
        return self.model_dump()



class SystemChecker:
    """
    系統自檢器。
    
    檢查各項依賴與模組是否正常運作。
    """
    
    def __init__(self):
        """初始化檢查器。"""
        self.results: list[dict[str, Any]] = []
        self.errors: list[ErrorReport] = []
    
    def check_python_version(self) -> dict[str, Any]:
        """檢查 Python 版本。"""
        version = sys.version_info
        passed = version >= (3, 10)
        return {
            "name": "Python 版本",
            "status": "✓ 通過" if passed else "✗ 失敗",
            "detail": f"{version.major}.{version.minor}.{version.micro}",
            "passed": passed,
        }
    
    def check_module(self, module_name: str, display_name: str) -> dict[str, Any]:
        """
        檢查模組是否可導入。
        
        Args:
            module_name: 模組名稱
            display_name: 顯示名稱
        """
        try:
            module = importlib.import_module(module_name)
            version = getattr(module, "__version__", "N/A")
            return {
                "name": display_name,
                "status": "✓ 通過",
                "detail": f"版本: {version}",
                "passed": True,
            }
        except ImportError as e:
            # 解析錯誤位置
            tb = traceback.extract_tb(e.__traceback__)
            file_path = tb[-1].filename if tb else None
            line_number = tb[-1].lineno if tb else None
            
            error = ErrorReport(
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                category="模組載入失敗",
                message=f"無法載入 {module_name}: {str(e)}",
                file_path=file_path,
                line_number=line_number,
                traceback=traceback.format_exc(),
                suggestion=f"請執行: pip install {module_name}",
            )
            self.errors.append(error)
            
            return {
                "name": display_name,
                "status": "✗ 失敗",
                "detail": f"未安裝: {str(e)}",
                "passed": False,
            }
    
    def check_src_module(self, module_path: str, display_name: str) -> dict[str, Any]:
        """
        檢查專案模組是否可導入。
        
        Args:
            module_path: 模組路徑 (如 src.server)
            display_name: 顯示名稱
        """
        try:
            module = importlib.import_module(module_path)
            
            # 嘗試獲取版本或描述資訊
            version_info = getattr(module, "__version__", None)
            if not version_info:
                # 嘗試讀取 docstring 第一行
                doc = inspect.getdoc(module)
                if doc:
                    version_info = doc.split('\n')[0][:30] + "..."
                else:
                    version_info = "已載入 (無版本資訊)"
            else:
                version_info = f"v{version_info}"
                
            return {
                "name": display_name,
                "status": "✓ 通過",
                "detail": version_info,
                "passed": True,
            }
        except Exception as e:
            # 解析錯誤位置
            tb = traceback.extract_tb(e.__traceback__)
            file_path = None
            line_number = None
            
            # 找到 src 目錄下的錯誤位置
            for frame in reversed(tb):
                if "src" in frame.filename:
                    file_path = frame.filename
                    line_number = frame.lineno
                    break
            
            if not file_path and tb:
                file_path = tb[-1].filename
                line_number = tb[-1].lineno
            
            error = ErrorReport(
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                category="模組錯誤",
                message=f"{module_path}: {str(e)}",
                file_path=file_path,
                line_number=line_number,
                traceback=traceback.format_exc(),
                suggestion="檢查模組程式碼是否有語法錯誤",
            )
            self.errors.append(error)
            
            return {
                "name": display_name,
                "status": "✗ 失敗",
                "detail": str(e)[:50],
                "passed": False,
            }
    
    def check_playwright(self) -> dict[str, Any]:
        """檢查 Playwright 瀏覽器。"""
        # [Standalone Mode] 設定便攜式瀏覽器路徑
        if getattr(sys, 'frozen', False):
            # 在打包模式下，瀏覽器位於 exe 同級的 browsers 資料夾
            portable_path = Path(sys.executable).parent / "browsers"
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(portable_path)

        try:
            from playwright.sync_api import sync_playwright
            
            # 檢查 Chromium 是否已安裝
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                browser.close()
            
            return {
                "name": "Playwright 瀏覽器",
                "status": "✓ 通過",
                "detail": "Chromium 已安裝",
                "passed": True,
            }
        except Exception as e:
            error = ErrorReport(
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                category="瀏覽器檢查失敗",
                message=str(e),
                suggestion="請執行: playwright install chromium",
            )
            self.errors.append(error)
            
            return {
                "name": "Playwright 瀏覽器",
                "status": "⚠ 警告",
                "detail": "Chromium 未安裝 (可選)",
                "passed": True,  # 可選功能
            }
    
    def check_directory(self, path: Path, name: str) -> dict[str, Any]:
        """檢查目錄是否存在。"""
        exists = path.exists()
        return {
            "name": name,
            "status": "✓ 通過" if exists else "✗ 失敗",
            "detail": str(path) if exists else "目錄不存在",
            "passed": exists,
        }
    
    def run_all_checks(self) -> list[dict[str, Any]]:
        """執行所有檢查。"""
        self.results.clear()
        self.errors.clear()
        
        # 基礎環境
        self.results.append(self.check_python_version())
        
        # 必要依賴
        dependencies = [
            ("mcp", "MCP SDK"),
            ("pydantic", "Pydantic"),
            ("pydantic_settings", "Pydantic Settings"),
            ("structlog", "Structlog"),
            ("aiosqlite", "Aiosqlite"),
            ("rich", "Rich"),
        ]
        
        for module, name in dependencies:
            self.results.append(self.check_module(module, name))
        
        # 可選依賴
        self.results.append(self.check_module("playwright", "Playwright"))
        
        # 專案核心模組 (固定清單)
        core_modules = [
            ("src.config", "配置模組"),
            ("src.security", "安全模組"),
            ("src.middleware", "中間件"),
        ]
        
        for module, name in core_modules:
            self.results.append(self.check_src_module(module, name))
        
        # 工具模組 (動態掃描)
        tool_modules = self._discover_tool_modules()
        for module, name in tool_modules:
            self.results.append(self.check_src_module(module, name))
        
        # 目錄結構
        self.results.append(self.check_directory(PROJECT_ROOT / "src", "源代碼目錄"))
        self.results.append(self.check_directory(PROJECT_ROOT / "tests", "測試目錄"))

        # Watchdog / DB / Plugin / Runtime 擴展診斷
        self.results.append(self.check_watchdog())
        self.results.append(self.check_database())
        self.results.append(self.check_plugins())
        self.results.append(self.check_runtime_definitions())

        return self.results
    
    def _discover_tool_modules(self) -> list[tuple[str, str]]:
        """
        動態探索工具模組。
        
        優先從 TOOL_REGISTRY 讀取，並補充掃描 src/tools/ 目錄下的 .py 檔案。
        
        Returns:
            list[tuple[str, str]]: (模組路徑, 顯示名稱) 列表
        """
        discovered = {}
        tools_dir = PROJECT_ROOT / "src" / "tools"
        
        # 方法 1: 從 TOOL_REGISTRY 讀取 (優先)
        try:
            from src.tools import TOOL_REGISTRY
            for feature_name, module_path, _ in TOOL_REGISTRY:
                # 生成友善的顯示名稱
                display_name = feature_name.replace("_", " ").title() + "工具"
                discovered[module_path] = display_name
        except ImportError:
            pass  # 如果無法導入，繼續使用目錄掃描
        
        # 方法 2: 掃描 src/tools/ 目錄補充遺漏的模組
        if tools_dir.exists():
            for py_file in tools_dir.glob("*.py"):
                if py_file.name.startswith("_"):
                    continue  # 跳過 __init__.py 等
                
                module_name = py_file.stem
                module_path = f"src.tools.{module_name}"
                
                if module_path not in discovered:
                    # 生成友善的顯示名稱
                    display_name = module_name.replace("_", " ").title() + "工具"
                    discovered[module_path] = display_name
        
        return list(discovered.items())

    
    def check_watchdog(self) -> dict[str, Any]:
        """檢查 EventLoopWatchdog 是否正常初始化。"""
        try:
            from src.utils.watchdog import get_watchdog
            watchdog = get_watchdog()
            stats = watchdog.get_stats()
            is_running = stats.get("running", False)
            max_lag = stats.get("max_lag_seconds", 0.0)
            status_text = "執行中" if is_running else "已初始化 (尚未啟動)"
            return {
                "name": "Watchdog 狀態",
                "status": "✓ 通過",
                "detail": f"{status_text}，最大延遲: {max_lag:.4f}s",
                "passed": True,
            }
        except Exception as e:
            return {
                "name": "Watchdog 狀態",
                "status": "✗ 失敗",
                "detail": f"初始化失敗: {str(e)[:60]}",
                "passed": False,
            }

    def check_database(self) -> dict[str, Any]:
        """檢查 aiosqlite 模組與 data/local.db 是否存在。"""
        try:
            import aiosqlite  # noqa: F401
        except ImportError:
            return {
                "name": "資料庫連接",
                "status": "✗ 失敗",
                "detail": "aiosqlite 未安裝，請執行: pip install aiosqlite",
                "passed": False,
            }

        db_path = PROJECT_ROOT / "data" / "local.db"
        if db_path.exists():
            size_kb = db_path.stat().st_size / 1024
            return {
                "name": "資料庫連接",
                "status": "✓ 通過",
                "detail": f"local.db 存在 ({size_kb:.1f} KB)",
                "passed": True,
            }
        else:
            return {
                "name": "資料庫連接",
                "status": "⚠ 警告",
                "detail": "data/local.db 尚未建立 (首次啟動後自動建立)",
                "passed": True,  # DB 不存在是正常的首次啟動情境
            }

    def check_plugins(self) -> dict[str, Any]:
        """檢查 plugins/ 目錄並列出已安裝的 plugin。"""
        plugins_dir = PROJECT_ROOT / "plugins"
        if not plugins_dir.exists():
            return {
                "name": "Plugin 系統",
                "status": "⚠ 警告",
                "detail": "plugins/ 目錄不存在",
                "passed": True,  # 可選功能
            }

        plugin_dirs = [
            entry.name for entry in plugins_dir.iterdir()
            if entry.is_dir() and not entry.name.startswith("_")
        ]
        plugin_files = [
            entry.name for entry in plugins_dir.glob("*.py")
            if not entry.name.startswith("_")
        ]
        all_plugins = plugin_dirs + plugin_files
        count = len(all_plugins)

        if count == 0:
            detail = "已安裝: 0 個 plugin"
        else:
            sample = ", ".join(all_plugins[:5])
            suffix = f"... 等 {count} 個" if count > 5 else f"共 {count} 個"
            detail = f"{sample} ({suffix})"

        return {
            "name": "Plugin 系統",
            "status": "✓ 通過",
            "detail": detail,
            "passed": True,
        }

    def check_runtime_definitions(self) -> dict[str, Any]:
        """檢查 runtime/ 目錄下的 agent/policy/workflow 定義數量。"""
        runtime_dir = PROJECT_ROOT / "runtime"
        if not runtime_dir.exists():
            return {
                "name": "Runtime 定義",
                "status": "⚠ 警告",
                "detail": "runtime/ 目錄不存在",
                "passed": True,  # 可選功能
            }

        counts: dict[str, int] = {}
        for category in ("agent", "policy", "workflow"):
            category_dir = runtime_dir / category
            if category_dir.exists():
                counts[category] = sum(
                    1 for f in category_dir.rglob("*")
                    if f.is_file() and not f.name.startswith("_")
                )
            else:
                counts[category] = 0

        detail = (
            f"agent: {counts['agent']} | "
            f"policy: {counts['policy']} | "
            f"workflow: {counts['workflow']}"
        )
        return {
            "name": "Runtime 定義",
            "status": "✓ 通過",
            "detail": detail,
            "passed": True,
        }

    def save_error_reports(self) -> Path | None:
        """
        儲存錯誤報告到檔案。
        
        Returns:
            報告檔案路徑，若無錯誤則返回 None
        """
        if not self.errors:
            return None
        
        # 確保目錄存在
        ERROR_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        
        # 生成報告檔名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = ERROR_REPORTS_DIR / f"error_report_{timestamp}.json"
        
        # 儲存報告
        report_data = {
            "generated_at": datetime.now().isoformat(),
            "errors_count": len(self.errors),
            "errors": [e.to_dict() for e in self.errors],
        }
        
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2)
        
        return report_path


###
# [Main GUI Class]
###
# 啟動器主程式邏輯
class MCPServerLauncher:
    """
    MCP 伺服器圖形化啟動器 (增強版)。
    
    提供：
    - 一鍵啟動/停止伺服器
    - 功能模組開關
    - 即時日誌顯示
    - 系統自檢
    - 錯誤報告
    """
    
    def __init__(self, root: tk.Tk):
        """初始化啟動器 GUI。"""
        self.root = root
        self.root.title("統一代理生態系統 MCP 伺服器")
        self.root.geometry("800x700")
        self.root.minsize(700, 600)
        
        # 伺服器進程
        self._process: subprocess.Popen | None = None
        self._running = False
        
        # 系統檢查器
        self.checker = SystemChecker()
        
        # 自動依賴檢測與安裝 (首次啟動)
        self._check_and_install_dependencies()
        
        # 配置變數
        self.var_read_only = tk.BooleanVar(value=False)
        self.var_feature_db = tk.BooleanVar(value=True)
        self.var_feature_browser = tk.BooleanVar(value=True)
        self.var_feature_infra = tk.BooleanVar(value=True)
        self.var_feature_debug = tk.BooleanVar(value=True)
        self.var_feature_quality = tk.BooleanVar(value=True)
        self.var_feature_git = tk.BooleanVar(value=True)
        self.var_feature_search = tk.BooleanVar(value=True)
        self.var_feature_iteration = tk.BooleanVar(value=True)
        self.var_headless = tk.BooleanVar(value=True)
        
        # 構建 UI
        self._setup_styles()
        self._create_widgets()
        
        # 關閉事件
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
        
        # 初始化系統匣
        self._setup_tray_icon()
        
        # 綁定最小化事件
        self.root.bind("<Unmap>", self._on_minimize_event)
    
    def _check_and_install_dependencies(self) -> None:
        """檢測並自動安裝缺失的依賴。"""
        # [Standalone Mode]
        if getattr(sys, 'frozen', False):
            # 檢查便攜式瀏覽器
            portable_path = Path(sys.executable).parent / "browsers"
            if not portable_path.exists():
                if messagebox.askyesno("首次設定", "檢測到缺少瀏覽器核心，是否立即下載？\n(將下載 Chromium 到本地目錄)"):
                    self._install_dependencies(["browser"])
            return

        # [Development Mode]
        missing_deps = []
        
        # 檢查核心依賴
        try:
            import mcp  # noqa: F401
        except ImportError:
            missing_deps.append("mcp")

        try:
            import pydantic  # noqa: F401
        except ImportError:
            missing_deps.append("pydantic")

        try:
            import structlog  # noqa: F401
        except ImportError:
            missing_deps.append("structlog")

        try:
            import pystray  # noqa: F401
        except ImportError:
            missing_deps.append("pystray")

        try:
            from PIL import Image  # noqa: F401
        except ImportError:
            missing_deps.append("pillow")
        
        # 如果有缺失的依賴，詢問是否安裝
        if missing_deps:
            msg = f"檢測到缺失的依賴：\n{', '.join(missing_deps)}\n\n是否要自動安裝？"
            if messagebox.askyesno("依賴檢測", msg):
                self._install_dependencies(missing_deps)
    
    def _install_dependencies(self, deps: list) -> None:
        """安裝指定的依賴。"""
        import subprocess as sp
        
        # 顯示進度視窗
        progress = tk.Toplevel(self.root)
        progress.title("安裝依賴中...")
        progress.geometry("400x150")
        progress.transient(self.root)
        progress.grab_set()
        
        ttk.Label(progress, text="正在安裝依賴，請稍候...", font=("Arial", 12)).pack(pady=20)
        progress_bar = ttk.Progressbar(progress, mode="indeterminate", length=300)
        progress_bar.pack(pady=10)
        progress_bar.start()
        
        status_label = ttk.Label(progress, text="")
        status_label.pack(pady=10)
        
        def install():
            try:
                # [Standalone Mode] 安裝瀏覽器
                if "browser" in deps and getattr(sys, 'frozen', False):
                    status_label.config(text="正在下載 Chromium (這可能需要幾分鐘)...")
                    # 設定環境變數
                    portable_path = Path(sys.executable).parent / "browsers"
                    env = os.environ.copy()
                    env["PLAYWRIGHT_BROWSERS_PATH"] = str(portable_path)
                    
                    result = sp.run(
                        [sys.executable, "--install-browser"],
                        env=env,
                        capture_output=True,
                        text=True
                    )
                    
                    if result.returncode != 0:
                        raise Exception(f"下載失敗: {result.stderr}")
                        
                    progress.after(0, lambda: progress.destroy())
                    messagebox.showinfo("完成", "瀏覽器下載完成！")
                    return

                # [Development Mode]
                # 先嘗試安裝專案本身
                status_label.config(text="安裝專案依賴...")
                result = sp.run(
                    [sys.executable, "-m", "pip", "install", "-e", str(PROJECT_ROOT)],
                    capture_output=True,
                    text=True,
                    timeout=300
                )
                
                if result.returncode != 0:
                    # 如果失敗，嘗試單獨安裝
                    for dep in deps:
                        status_label.config(text=f"安裝 {dep}...")
                        sp.run(
                            [sys.executable, "-m", "pip", "install", dep],
                            capture_output=True,
                            timeout=120
                        )
                
                progress.after(0, lambda: progress.destroy())
                messagebox.showinfo("完成", "依賴安裝完成！請重新啟動程式。")
            except Exception as e:
                progress.after(0, lambda: progress.destroy())
                messagebox.showerror("錯誤", f"安裝失敗：{e}")
        
        threading.Thread(target=install, daemon=True).start()
        
    def _setup_styles(self) -> None:
        """設定主題樣式。"""
        style = ttk.Style()
        
        if "clam" in style.theme_names():
            style.theme_use("clam")
        
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Status.TLabel", font=("Segoe UI", 10))
        style.configure("Pass.TLabel", foreground="green")
        style.configure("Fail.TLabel", foreground="red")
        style.configure("Warn.TLabel", foreground="orange")
    
    def _create_widgets(self) -> None:
        """建立所有 UI 元件。"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding=15)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # === 標題區 ===
        title_frame = ttk.Frame(main_frame)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(
            title_frame, 
            text="🚀 MCP 伺服器控制台",
            style="Title.TLabel"
        ).pack(side=tk.LEFT)
        
        self.status_label = ttk.Label(
            title_frame,
            text="● 已停止",
            style="Status.TLabel",
            foreground="gray"
        )
        self.status_label.pack(side=tk.RIGHT)
        
        # === 分頁區 ===
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # 分頁 1: 控制台
        self._create_control_tab()
        
        # 分頁 2: 連線監控
        self._create_connection_tab()
        
        # 分頁 3: 請求紀錄 (New)
        self._create_request_log_tab()
        
        # 分頁 4: 系統自檢
        self._create_diagnostic_tab()
        
        # 分頁 5: 錯誤報告 (Deprecated, merged into Diagnostics)
        # self._create_error_tab()
        
        # 分頁 6: 崩潰分析 (New)
        self._create_crash_tab()
        
        # 分頁 7: MCP Inspector
        self._create_inspector_tab()
        
        # 分頁 8: 資料庫管理 (New)
        self._create_database_tab()

        # 分頁: Runtime 管理 (Phase 5)
        self._create_runtime_tab()

        # 分頁 2.5: 認知引擎 (New L5)
        self._create_cognitive_tab()

        # 分頁 2.6: 智慧循環 (Updated L5)
        self._create_smart_cycle_v2_tab()
        
        # 分頁 10: 治理審計 (Phase C)
        self._create_governance_tab()

        # 分頁: Plugin 管理 (Phase C)
        self._create_plugin_tab()

        # 分頁 9: 關於 (Version & Usage)
        self._create_about_tab()

    def _create_runtime_tab(self) -> None:
        """建立 Runtime 管理分頁 (Phase 5)。"""
        self.runtime_tab = RuntimeTab(self.notebook, self)

    def _create_cognitive_tab(self) -> None:
        """建立認知引擎分頁 (L5)。"""
        # 使用外部定義的 Tab 邏輯，傳入 notebook 與 parent (self)
        self.cognitive_tab = CognitiveTab(self.notebook, self)

    def _create_smart_cycle_v2_tab(self) -> None:
        """建立智慧循環分頁 (L5)。"""
        self.smart_cycle_tab = SmartCycleTab(self.notebook, self)

    ###
    # [UI Features - Control Tab]
    ###
    # 控制台分頁邏輯
    def _create_control_tab(self) -> None:
        """建立控制台分頁。"""
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="🎛️ 控制台")
        
        # 配置區
        config_frame = ttk.LabelFrame(tab, text="伺服器配置", padding=10)
        config_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Checkbutton(
            config_frame, text="唯讀模式", variable=self.var_read_only
        ).grid(row=0, column=0, sticky=tk.W, pady=2)
        
        ttk.Checkbutton(
            config_frame, text="無頭模式", variable=self.var_headless
        ).grid(row=0, column=1, sticky=tk.W, pady=2, padx=(20, 0))
        
        # 功能模組區
        feature_frame = ttk.LabelFrame(tab, text="功能模組", padding=10)
        feature_frame.pack(fill=tk.X, pady=(0, 10))
        
        features = [
            ("數據庫", self.var_feature_db),
            ("瀏覽器", self.var_feature_browser),
            ("基礎設施", self.var_feature_infra),
            ("調試", self.var_feature_debug),
            ("品質管控", self.var_feature_quality),
            ("Git 版控", self.var_feature_git),
            ("搜尋", self.var_feature_search),
            ("智慧迭代", self.var_feature_iteration),
        ]
        
        for i, (text, var) in enumerate(features):
            row = i // 4
            col = i % 4
            ttk.Checkbutton(feature_frame, text=text, variable=var).grid(
                row=row, column=col, sticky=tk.W, padx=(0, 15), pady=2
            )
        
        # 按鈕區
        button_frame = ttk.Frame(tab)
        button_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.start_btn = ttk.Button(
            button_frame, text="▶ 啟動伺服器", command=self._start_server
        )
        self.start_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        self.stop_btn = ttk.Button(
            button_frame, text="■ 停止", command=self._stop_server, state=tk.DISABLED
        )
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            button_frame, text="📋 複製配置", command=self._copy_mcp_config
        ).pack(side=tk.RIGHT)
        
        # 日誌區
        log_frame = ttk.LabelFrame(tab, text="伺服器日誌", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=12, font=("Consolas", 9),
            bg="#1e1e1e", fg="#d4d4d4", insertbackground="white"
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        self._log("MCP 伺服器啟動器已就緒")
        self._log(f"專案路徑: {PROJECT_ROOT}")
    
    ###
    # [UI Features - Connection Monitor]
    ###
    # 連線監控分頁邏輯
    def _create_connection_tab(self) -> None:
        """建立連線監控分頁。"""
        import socket
        
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="🔗 連線監控")
        
        # 伺服器資訊區
        info_frame = ttk.LabelFrame(tab, text="伺服器資訊", padding=10)
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 取得本機資訊
        try:
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
        except Exception:
            hostname = "Unknown"
            local_ip = "127.0.0.1"
        
        info_grid = ttk.Frame(info_frame)
        info_grid.pack(fill=tk.X)
        
        ttk.Label(info_grid, text="主機名稱:", font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky=tk.W)
        ttk.Label(info_grid, text=hostname).grid(row=0, column=1, sticky=tk.W, padx=(10, 30))
        
        ttk.Label(info_grid, text="本機 IP:", font=("Segoe UI", 9, "bold")).grid(row=0, column=2, sticky=tk.W)
        self.ip_label = ttk.Label(info_grid, text=local_ip, foreground="blue")
        self.ip_label.grid(row=0, column=3, sticky=tk.W, padx=(10, 30))
        
        ttk.Label(info_grid, text="協議:", font=("Segoe UI", 9, "bold")).grid(row=0, column=4, sticky=tk.W)
        ttk.Label(info_grid, text="stdio").grid(row=0, column=5, sticky=tk.W, padx=(10, 0))
        
        # 連線說明
        guide_frame = ttk.LabelFrame(tab, text="如何連線 MCP 伺服器", padding=10)
        guide_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 顯示自動偵測的 Python 路徑
        path_frame = ttk.Frame(guide_frame)
        path_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Label(path_frame, text="偵測 Python:").pack(side=tk.LEFT)
        self.python_path_var = tk.StringVar(value=sys.executable)
        path_entry = ttk.Entry(path_frame, textvariable=self.python_path_var, width=50, state="readonly")
        path_entry.pack(side=tk.LEFT, padx=(5, 0), fill=tk.X, expand=True)
        
        guide_text = """1. 在 Cursor 中，編輯 .cursor/mcp.json 檔案
2. 加入以下配置（點擊「複製配置」按鈕可自動複製）
3. 重新啟動 Cursor 即可連接"""
        
        ttk.Label(guide_frame, text=guide_text, justify=tk.LEFT).pack(anchor=tk.W)
        
        # 按鈕區
        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Button(
            btn_frame, text="📋 複製 MCP 配置", command=self._copy_mcp_config
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            btn_frame, text="🔄 重新整理", command=self._refresh_connections
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            btn_frame, text="📂 開啟連線記錄", command=self._open_connection_logs
        ).pack(side=tk.LEFT)
        
        # 連線狀態
        self.conn_status_label = ttk.Label(btn_frame, text="狀態: 未啟動", foreground="gray")
        self.conn_status_label.pack(side=tk.RIGHT)
        
        # 連線歷史
        history_frame = ttk.LabelFrame(tab, text="連線歷史記錄", padding=5)
        history_frame.pack(fill=tk.BOTH, expand=True)
        
        columns = ("連線 ID", "客戶端", "IP", "連線時間", "請求數", "狀態")
        self.conn_tree = ttk.Treeview(history_frame, columns=columns, show="headings", height=10)
        
        self.conn_tree.heading("連線 ID", text="連線 ID")
        self.conn_tree.heading("客戶端", text="客戶端")
        self.conn_tree.heading("IP", text="IP")
        self.conn_tree.heading("連線時間", text="連線時間")
        self.conn_tree.heading("請求數", text="請求數")
        self.conn_tree.heading("狀態", text="狀態")
        
        self.conn_tree.column("連線 ID", width=80)
        self.conn_tree.column("客戶端", width=100)
        self.conn_tree.column("IP", width=120)
        self.conn_tree.column("連線時間", width=180)
        self.conn_tree.column("請求數", width=60, anchor=tk.CENTER)
        self.conn_tree.column("狀態", width=60, anchor=tk.CENTER)
        
        scrollbar = ttk.Scrollbar(history_frame, orient=tk.VERTICAL, command=self.conn_tree.yview)
        self.conn_tree.configure(yscrollcommand=scrollbar.set)
        
        self.conn_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 系統健康區塊
        health_frame = ttk.LabelFrame(tab, text="系統健康", padding=10)
        health_frame.pack(fill=tk.X, pady=(10, 0))

        health_grid = ttk.Frame(health_frame)
        health_grid.pack(fill=tk.X)

        # Row 0: CPU / Memory
        ttk.Label(health_grid, text="CPU 使用率:", font=("Segoe UI", 9, "bold")).grid(
            row=0, column=0, sticky=tk.W, pady=2
        )
        self.health_cpu_label = ttk.Label(health_grid, text="--")
        self.health_cpu_label.grid(row=0, column=1, sticky=tk.W, padx=(10, 30))

        ttk.Label(health_grid, text="記憶體使用率:", font=("Segoe UI", 9, "bold")).grid(
            row=0, column=2, sticky=tk.W, pady=2
        )
        self.health_mem_label = ttk.Label(health_grid, text="--")
        self.health_mem_label.grid(row=0, column=3, sticky=tk.W, padx=(10, 0))

        # Row 1: Event Loop Lag / Uptime
        ttk.Label(health_grid, text="Event Loop 延遲:", font=("Segoe UI", 9, "bold")).grid(
            row=1, column=0, sticky=tk.W, pady=2
        )
        self.health_lag_label = ttk.Label(health_grid, text="--")
        self.health_lag_label.grid(row=1, column=1, sticky=tk.W, padx=(10, 30))

        ttk.Label(health_grid, text="執行時間:", font=("Segoe UI", 9, "bold")).grid(
            row=1, column=2, sticky=tk.W, pady=2
        )
        self.health_uptime_label = ttk.Label(health_grid, text="--")
        self.health_uptime_label.grid(row=1, column=3, sticky=tk.W, padx=(10, 0))

        # 刷新控制列
        health_ctrl_frame = ttk.Frame(health_frame)
        health_ctrl_frame.pack(fill=tk.X, pady=(8, 0))

        ttk.Button(
            health_ctrl_frame, text="🔄 刷新健康資料", command=self._refresh_health_stats
        ).pack(side=tk.LEFT, padx=(0, 10))

        self.var_health_auto_refresh = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            health_ctrl_frame,
            text="自動刷新 (每 5 秒)",
            variable=self.var_health_auto_refresh,
            command=self._toggle_health_auto_refresh,
        ).pack(side=tk.LEFT)

        self.health_last_update_label = ttk.Label(health_ctrl_frame, text="", foreground="gray")
        self.health_last_update_label.pack(side=tk.RIGHT)

        # 載入歷史記錄
        self._refresh_connections()

    def _refresh_health_stats(self) -> None:
        """讀取 Watchdog 與 psutil 健康資料並更新 UI。"""
        import time
        import psutil

        try:
            process = psutil.Process()
            cpu_percent = process.cpu_percent(interval=0.1)
            memory_mb = process.memory_info().rss / (1024 * 1024)
            uptime_sec = time.time() - process.create_time()
        except Exception:
            cpu_percent = 0.0
            memory_mb = 0.0
            uptime_sec = 0.0

        from src.utils.watchdog import get_watchdog
        stats = get_watchdog().get_stats()
        lag_sec = stats["current_lag_seconds"]

        # Format uptime as HH:MM:SS
        uptime_hours = int(uptime_sec // 3600)
        uptime_minutes = int((uptime_sec % 3600) // 60)
        uptime_seconds = int(uptime_sec % 60)
        uptime_str = f"{uptime_hours:02d}:{uptime_minutes:02d}:{uptime_seconds:02d}"

        self.health_cpu_label.config(text=f"{cpu_percent:.1f}%")
        self.health_mem_label.config(text=f"{memory_mb:.1f} MB")
        self.health_lag_label.config(text=f"{lag_sec:.4f}s")
        self.health_uptime_label.config(text=uptime_str)

        now_str = datetime.now().strftime("%H:%M:%S")
        self.health_last_update_label.config(text=f"最後更新: {now_str}")

    def _toggle_health_auto_refresh(self) -> None:
        """開啟或關閉健康資料自動刷新。"""
        if self.var_health_auto_refresh.get():
            self._schedule_health_auto_refresh()

    def _schedule_health_auto_refresh(self) -> None:
        """每 5 秒排程一次健康資料刷新。"""
        if not self.var_health_auto_refresh.get():
            return
        self._refresh_health_stats()
        self.root.after(5000, self._schedule_health_auto_refresh)

    def _refresh_connections(self) -> None:
        """重新整理連線記錄 (優先從 SQLite 讀取)。"""
        # 清除舊資料
        for item in self.conn_tree.get_children():
            self.conn_tree.delete(item)
            
        # 嘗試從 DB 讀取
        if self._load_connections_from_db():
            return
            
        # Fallback: 從 JSONL 讀取
        self._load_connections_from_file()

        # 載入請求日誌 (若分頁存在)
        if hasattr(self, 'req_tree'):
            self._refresh_request_logs()

    def _load_connections_from_db(self) -> bool:
        """從 SQLite 讀取連線記錄。"""
        import sqlite3
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        if not db_path.exists():
            return False

        try:
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT connection_id, client_name, local_ip, connected_at, request_count, status, client_pid
                FROM connection_logs
                ORDER BY id DESC
                LIMIT 50
            """)
            rows = cursor.fetchall()
            conn.close()
            
            if not rows:
                return False

            active_count = 0
            for row in rows:
                pid = row["client_pid"] or 0
                is_alive = self._is_pid_running(pid) if pid else False
                db_status = row["status"]
                
                if db_status == "active" and not is_alive:
                    status = "🔴 已斷開 (異常用戶端退出)"
                elif is_alive:
                    status = "🟢 活躍"
                    active_count += 1
                else:
                    status = "🔴 已斷開"
                
                conn_time = str(row["connected_at"])[:19].replace("T", " ") if row["connected_at"] else ""
                
                self.conn_tree.insert("", tk.END, values=(
                    row["connection_id"] or "N/A",
                    row["client_name"] or "Unknown",
                    row["local_ip"] or "N/A",
                    conn_time,
                    row["request_count"] or 0,
                    status,
                ))
            
            self._update_connection_status_label(active_count)
            return True
            
        except Exception:
            return False

    def _load_connections_from_file(self) -> None:
        """從 JSONL 檔案讀取連線記錄 (Fallback)。"""
        conn_log_file = PROJECT_ROOT / "logs" / "connections" / "connections.jsonl"
        
        if not conn_log_file.exists():
            self.conn_tree.insert("", tk.END, values=("--", "尚無連線記錄", "--", "--", "--", "--"))
            return
        
        try:
            # 1. 讀取歷史記錄
            connections_map = self._read_conn_history(conn_log_file)
            
            # 2. 讀取即時監控數據
            self._merge_active_monitor(connections_map)
            
            # 3. 顯示數據
            unique_conns = list(connections_map.values())
            unique_conns.reverse() 
            active_count = 0
            
            for conn in unique_conns[:50]:
                pid = conn.get("pid", 0)
                is_alive = self._is_pid_running(pid) if pid else False
                
                status = "🔴 已斷開"
                if conn.get("is_active", False) and not is_alive:
                    status = "🔴 已斷開 (異常用戶端退出)"
                elif is_alive:
                    status = "🟢 活躍"
                    active_count += 1
                
                conn_time = conn.get("connected_at", "")[:19].replace("T", " ")
                
                self.conn_tree.insert("", tk.END, values=(
                    conn.get("connection_id", "N/A"),
                    conn.get("client_name", "Unknown"),
                    conn.get("local_ip", "N/A"),
                    conn_time,
                    conn.get("request_count", 0),
                    status,
                ))
            
            self._update_connection_status_label(active_count)
                
        except Exception as e:
            self.conn_tree.insert("", tk.END, values=("--", f"載入失敗: {e}", "--", "--", "--", "--"))

    def _read_conn_history(self, path: Path) -> dict:
        data = {}
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    conn = json.loads(line.strip())
                    if cid := conn.get("connection_id"):
                        data[cid] = conn
                except Exception:
                    pass
        return data

    def _merge_active_monitor(self, data_map: dict) -> None:
        monitor_file = get_log_dir("connections") / "monitor.json"
        if monitor_file.exists():
            try:
                with open(monitor_file, "r", encoding="utf-8") as f:
                    active = json.load(f)
                    for cid, cdata in active.items():
                        if cid in data_map:
                            data_map[cid].update(cdata)
                        else:
                            data_map[cid] = cdata
            except Exception:
                pass

    def _is_pid_running(self, pid: int) -> bool:
        """檢查 PID 是否存活 (Windows)。"""
        if not pid:
            return False
        import ctypes
        kernel32 = ctypes.windll.kernel32
        PROCESS_QUERY_INFORMATION = 0x0400
        PROCESS_VM_READ = 0x0010
        try:
            handle = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
            if handle:
                exit_code = ctypes.c_ulong()
                kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
                kernel32.CloseHandle(handle)
                return exit_code.value == 259  # STILL_ACTIVE = 259
            return False
        except Exception:
            return False

    def _update_connection_status_label(self, active_count: int) -> None:
        """更新連線狀態標籤。"""
        # 優先級 1: GUI 啟動的子進程
        if self._process and self._process.poll() is None:
            self.conn_status_label.config(text="狀態: 🟢 伺服器運行中 (本地)", foreground="green")
        # 優先級 2: 檢測到活躍的外部連線 (如 Cursor)
        elif active_count > 0:
            self.conn_status_label.config(text=f"狀態: 🟢 伺服器運行中 (外部 x{active_count})", foreground="green")
        else:
            self.conn_status_label.config(text="狀態: ⚫ 伺服器未啟動", foreground="gray")

    ###
    # [System Tray Integration]
    ###
    # 系統匣圖示與最小化邏輯
    def _setup_tray_icon(self):
        """設定系統匣圖示。"""
        try:
            import pystray
            from PIL import Image
            
            # 載入圖示
            icon_path = PROJECT_ROOT / "resources" / "icon.png"
            if icon_path.exists():
                image = Image.open(icon_path)
            else:
                # 簡單的備用圖示 (色塊)
                image = Image.new('RGB', (64, 64), color=(0, 255, 255))
            
            def create_image():
                return image

            def on_restore(icon, item):
                self.root.after(0, self._restore_window)

            def on_quit(icon, item):
                self.root.after(0, self._on_closing, True)

            menu = (
                pystray.MenuItem('Show', on_restore, default=True),
                pystray.MenuItem('Quit', on_quit),
            )
            
            self.tray_icon = pystray.Icon("mcp_server", image, "Agent Runtime MCP", menu)
            
            # 在線程中運行
            threading.Thread(target=self.tray_icon.run, daemon=True).start()
            
        except ImportError:
            pass # 沒安裝 pystray 就不啟用

    def _restore_window(self):
        """還原視窗。"""
        self.root.deiconify()
        self.root.state('normal')
        self.root.lift()
        self.root.focus_force()

    def _minimize_to_tray(self):
        """最小化至系統匣。"""
        if hasattr(self, 'tray_icon'):
            self.root.withdraw()
            # 氣泡提示 (僅在第一次最小化時顯示，避免煩人)
            if not getattr(self, '_tray_notified', False):
                if hasattr(self.tray_icon, 'notify'):
                    try:
                        self.tray_icon.notify("伺服器仍在背景運行", "已最小化至系統匣")
                        self._tray_notified = True
                    except Exception:
                        pass
        else:
            self.root.iconify()

    def _on_minimize_event(self, event):
        """處理視窗最小化事件 (<Unmap>)。"""
        # 確保是主視窗的事件，且狀態為 iconic (最小化)
        if event.widget == self.root and self.root.state() == 'iconic':
            # 延遲執行，避免與 Tkinter 內部狀態衝突
            self.root.after(10, self._minimize_to_tray)

    def _on_closing(self, force=False):
        """關閉視窗事件 (支援最小化到系統匣)。"""
        # 如果不是強制退出，且有系統匣，則隱藏
        if not force and hasattr(self, 'tray_icon'):
            self._minimize_to_tray()
            return

        if self._process and self._process.poll() is None:
            if messagebox.askokcancel("退出", "伺服器正在運行，確定要停止並退出嗎？"):
                self._stop_server()
                if hasattr(self, 'tray_icon'):
                    self.tray_icon.stop()
                self.root.destroy()
        else:
            if hasattr(self, 'tray_icon'):
                self.tray_icon.stop()
            self.root.destroy()

    ###
    # [UI Features - Request Logs]
    ###
    # 請求日誌分頁邏輯
    def _refresh_request_logs(self) -> None:
        """重新整理請求日誌 (優先從 SQLite 讀取)。"""
        import sqlite3
        
        for item in self.req_tree.get_children():
            self.req_tree.delete(item)
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        
        # 優先從 SQLite 讀取
        if db_path.exists():
            try:
                conn = sqlite3.connect(str(db_path))
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT timestamp, tool_name, duration_ms, status, args, kwargs, result, error
                    FROM request_logs
                    ORDER BY id DESC
                    LIMIT 100
                """)
                rows = cursor.fetchall()
                conn.close()
                
                for row in rows:
                    status_icon = "🟢" if row["status"] == "success" else "🔴"
                    time_str = str(row["timestamp"])[11:19] if row["timestamp"] else ""
                    
                    item_id = self.req_tree.insert("", tk.END, values=(
                        time_str,
                        row["tool_name"] or "Unknown",
                        f"{row['duration_ms'] or 0} ms",
                        status_icon
                    ))
                    
                    # 儲存完整資料供點擊查看
                    req_data = {
                        "timestamp": row["timestamp"],
                        "tool_name": row["tool_name"],
                        "duration_ms": row["duration_ms"],
                        "status": row["status"],
                        "args": json.loads(row["args"]) if row["args"] else [],
                        "kwargs": json.loads(row["kwargs"]) if row["kwargs"] else {},
                        "result": row["result"],
                        "error": row["error"]
                    }
                    self.req_tree.item(item_id, tags=(json.dumps(req_data),))
                return
            except Exception:
                pass  # Fallback to JSONL
        
        # Fallback: 從 JSONL 讀取
        req_log_file = get_log_dir("requests") / "requests.jsonl"
        if not req_log_file.exists():
            return

        try:
            with open(req_log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            for line in reversed(lines[-100:]):
                try:
                    req = json.loads(line.strip())
                    status_icon = "🟢" if req.get("status") == "success" else "🔴"
                    time_str = req.get("timestamp", "")[11:19]
                    
                    item_id = self.req_tree.insert("", tk.END, values=(
                        time_str,
                        req.get("tool_name", "Unknown"),
                        f"{req.get('duration_ms', 0)} ms",
                        status_icon
                    ))
                    self.req_tree.item(item_id, tags=(json.dumps(req),))
                except Exception:
                    pass
        except Exception:
            pass

    ###
    # [UI Features - Crash Analysis]
    ###
    # 崩潰分析分頁邏輯
    def _create_crash_tab(self) -> None:
        """建立崩潰分析分頁。"""
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="🐞 崩潰分析")
        
        # 上方工具列
        toolbar = ttk.Frame(tab)
        toolbar.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Button(
            toolbar, text="🔄 重新整理", command=self._refresh_crash_list
        ).pack(side=tk.LEFT)
        
        ttk.Label(
            toolbar, text="雙擊項目查看詳細堆疊追蹤與變數狀態", foreground="gray"
        ).pack(side=tk.LEFT, padx=10)
        
        # 主分割視窗
        paned = tk.PanedWindow(tab, orient=tk.HORIZONTAL, sashrelief=tk.RAISED)
        paned.pack(fill=tk.BOTH, expand=True)
        
        # 左側：列表
        list_frame = ttk.Frame(paned)
        paned.add(list_frame, width=300)
        
        columns = ("time", "type", "message")
        self.crash_tree = ttk.Treeview(
            list_frame, columns=columns, show="headings", selectmode="browse"
        )
        self.crash_tree.heading("time", text="時間")
        self.crash_tree.heading("type", text="異常類型")
        self.crash_tree.heading("message", text="訊息")
        
        self.crash_tree.column("time", width=140)
        self.crash_tree.column("type", width=150)
        self.crash_tree.column("message", width=300)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.crash_tree.yview)
        self.crash_tree.configure(yscrollcommand=scrollbar.set)
        
        self.crash_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.crash_tree.bind("<Double-1>", self._on_crash_double_click)
        
        # 右側：詳情
        detail_frame = ttk.Frame(paned)
        paned.add(detail_frame)
        
        self.crash_text = tk.Text(detail_frame, wrap=tk.NONE, font=("Consolas", 10))
        text_scroll_y = ttk.Scrollbar(detail_frame, orient=tk.VERTICAL, command=self.crash_text.yview)
        text_scroll_x = ttk.Scrollbar(detail_frame, orient=tk.HORIZONTAL, command=self.crash_text.xview)
        self.crash_text.configure(yscrollcommand=text_scroll_y.set, xscrollcommand=text_scroll_x.set)
        
        text_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        text_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.crash_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 自動載入
        self._refresh_crash_list()

    def _refresh_crash_list(self) -> None:
        """刷新崩潰報告列表 (優先從 SQLite 讀取)。"""
        import sqlite3
        
        for item in self.crash_tree.get_children():
            self.crash_tree.delete(item)
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        
        # 優先從 SQLite 讀取
        if db_path.exists():
            try:
                conn = sqlite3.connect(str(db_path))
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT report_id, timestamp, exception_type, exception_message, stack_trace, system_state
                    FROM crash_reports
                    ORDER BY id DESC
                    LIMIT 50
                """)
                rows = cursor.fetchall()
                conn.close()
                
                if rows:
                    for row in rows:
                        ts = str(row["timestamp"]).replace("T", " ")[:19] if row["timestamp"] else ""
                        self.crash_tree.insert(
                            "", tk.END, 
                            values=(ts, row["exception_type"] or "Unknown", row["exception_message"] or ""),
                            tags=(json.dumps({
                                "report_id": row["report_id"],
                                "timestamp": row["timestamp"],
                                "exception_type": row["exception_type"],
                                "exception_message": row["exception_message"],
                                "stack_trace": row["stack_trace"],
                                "system_state": row["system_state"]
                            }),)
                        )
                    return
            except Exception:
                pass  # Fallback to JSON files
        
        # Fallback: 讀取 JSON 檔案
        crash_dir = PROJECT_ROOT / "logs" / "crashes"
        if not crash_dir.exists():
            return
            
        reports = []
        for f in crash_dir.glob("*.json"):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                    reports.append((f, data))
            except Exception:
                pass
            
        reports.sort(key=lambda x: x[1].get("timestamp", ""), reverse=True)
        
        for f, data in reports:
            ts = data.get("timestamp", "")
            exc = data.get("exception", {})
            self.crash_tree.insert(
                "", tk.END, 
                values=(ts.replace("T", " ")[:19], exc.get("type", "Unknown"), exc.get("message", "")),
                tags=(str(f),)
            )

    def _on_crash_double_click(self, event):
        """顯示崩潰詳情。"""
        item_id = self.crash_tree.selection()
        if not item_id:
            return
        
        filepath = self.crash_tree.item(item_id)["tags"][0]
        
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            self.crash_text.delete(1.0, tk.END)
            
            # 格式化輸出
            def w(text, tag=None):
                self.crash_text.insert(tk.END, text + "\n", tag)
            
            timestamp = data.get("timestamp", "").replace("T", " ")
            exc = data.get("exception", {})
            sys_info = data.get("system", {})
            
            w(f"Crash Report ID: {data.get('id')}")
            w(f"Time: {timestamp}")
            w("-" * 50)
            w(f"Exception: {exc.get('type')}: {exc.get('message')}")
            w(f"Module: {exc.get('module')}")
            w("\nSystem State:")
            w(f"  CPU: {sys_info.get('cpu_percent')}%")
            w(f"  Memory: {sys_info.get('memory_rss_mb')} MB")
            w(f"  Threads: {sys_info.get('threads')}")
            w("-" * 50)
            
            w("\nStack Trace (Most recent call last):")
            for frame in data.get("stack_trace", []):
                w(f"  File \"{frame['file']}\", line {frame['line']}, in {frame['func']}")
                locals_dict = frame.get("locals", {})
                if locals_dict:
                    w("    Locals:")
                    for k, v in locals_dict.items():
                        w(f"      {k} = {v}")
                w("")
                
        except Exception as e:
            self.crash_text.delete(1.0, tk.END)
            self.crash_text.insert(tk.END, f"Failed to load report: {e}")

    ###
    # [UI Features - Inspector Tab]
    ###
    # MCP Inspector 診斷分頁
    def _create_inspector_tab(self) -> None:
        """建立 MCP Inspector 分頁。"""
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="🔍 Inspector")
        
        # 說明區
        info_frame = ttk.LabelFrame(tab, text="關於 MCP Inspector", padding=10)
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        info_text = """MCP Inspector 用於診斷 AI 客戶端與 MCP Server 之間的通訊問題。
常見問題包括：STDOUT 污染、回傳格式錯誤、連線中斷等。"""
        ttk.Label(info_frame, text=info_text, wraplength=700, justify=tk.LEFT).pack(anchor=tk.W)
        
        # 控制區
        control_frame = ttk.LabelFrame(tab, text="診斷工具", padding=10)
        control_frame.pack(fill=tk.X, pady=(0, 10))
        
        btn_row1 = ttk.Frame(control_frame)
        btn_row1.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Button(
            btn_row1, 
            text="🔍 檢測 STDOUT 污染", 
            command=self._check_stdout_pollution
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            btn_row1, 
            text="📦 檢查模組載入狀態", 
            command=self._check_module_status
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            btn_row1, 
            text="📋 檢查請求日誌", 
            command=self._check_request_logs
        ).pack(side=tk.LEFT)
        
        btn_row2 = ttk.Frame(control_frame)
        btn_row2.pack(fill=tk.X)
        
        ttk.Button(
            btn_row2, 
            text="🧪 測試回傳格式", 
            command=self._test_response_format
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            btn_row2, 
            text="🔄 清除結果", 
            command=lambda: self.inspector_result.delete(1.0, tk.END)
        ).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Button(
            btn_row2,
            text="📋 複製結果",
            command=self._copy_results_to_clipboard
        ).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Button(
            btn_row2,
            text="💾 導出 CSV",
            command=self._export_results_to_csv
        ).pack(side=tk.LEFT)
        
        # 結果顯示區
        result_frame = ttk.LabelFrame(tab, text="診斷結果", padding=5)
        result_frame.pack(fill=tk.BOTH, expand=True)
        
        self.inspector_result = scrolledtext.ScrolledText(
            result_frame, height=15, font=("Consolas", 10),
            bg="#1e1e1e", fg="#d4d4d4", insertbackground="white"
        )
        self.inspector_result.pack(fill=tk.BOTH, expand=True)
        
        # 配置 tag 顏色
        self.inspector_result.tag_configure("success", foreground="#4CAF50")
        self.inspector_result.tag_configure("warning", foreground="#FFC107")
        self.inspector_result.tag_configure("error", foreground="#f44336")
        self.inspector_result.tag_configure("header", foreground="#2196F3", font=("Consolas", 10, "bold"))
    
    def _inspector_log(self, message: str, tag: str = None) -> None:
        """寫入 Inspector 結果區。"""
        self.inspector_result.insert(tk.END, message + "\n", tag)
        self.inspector_result.see(tk.END)

    def _copy_results_to_clipboard(self) -> None:
        """複製結果至剪貼簿。"""
        content = self.inspector_result.get(1.0, tk.END)
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        messagebox.showinfo("成功", "內容已複製到剪貼簿！")

    def _export_results_to_csv(self) -> None:
        """將結果導出為 CSV。"""
        import csv
        from tkinter import filedialog
        from datetime import datetime

        content = self.inspector_result.get(1.0, tk.END).strip()
        if not content:
            messagebox.showwarning("警告", "沒有內容可以導出！")
            return

        filename = f"mcp_inspection_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        filepath = filedialog.asksaveasfilename(
            initialfile=filename,
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv"), ("Text Files", "*.txt"), ("All Files", "*.*")]
        )

        if not filepath:
            return

        try:
            # 嘗試將類似 JSON 的結構解析為 CSV，如果只是純文字則按行導出
            lines = content.split('\n')
            with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(["Timestamp", "Type", "Content"]) # Header
                
                for line in lines:
                    if not line.strip():
                        continue
                    # 簡單分類：標題、INFO、WARNING
                    tag = "INFO"
                    if "===" in line:
                        tag = "HEADER"
                    elif "Warning" in line or "Failed" in line:
                        tag = "WARNING"
                    elif "Error" in line:
                        tag = "ERROR"
                    
                    writer.writerow([datetime.now().isoformat(), tag, line])
            
            messagebox.showinfo("成功", f"報告已儲存至：{filepath}")
        except Exception as e:
            messagebox.showerror("錯誤", f"導出失敗：{e}")
    
    def _check_stdout_pollution(self) -> None:
        """檢測 STDOUT 污染。"""
        self.inspector_result.delete(1.0, tk.END)
        self._inspector_log("=== STDOUT 污染檢測 ===", "header")
        self._inspector_log("")
        
        issues = []
        
        # 檢查 src/tools 目錄下的 print 語句
        tools_dir = PROJECT_ROOT / "src" / "tools"
        if tools_dir.exists():
            for py_file in tools_dir.glob("*.py"):
                try:
                    content = py_file.read_text(encoding="utf-8")
                    lines = content.split("\n")
                    for i, line in enumerate(lines, 1):
                        # 簡單檢測 print( 呼叫 (排除註解)
                        stripped = line.strip()
                        if stripped.startswith("#"):
                            continue
                        if "print(" in line and "# noqa" not in line:
                            issues.append(f"  {py_file.name}:{i} - {stripped[:50]}")
                except Exception:
                    pass
        
        if issues:
            self._inspector_log("⚠️ 發現潛在的 print() 呼叫:", "warning")
            for issue in issues[:10]:
                self._inspector_log(issue)
            if len(issues) > 10:
                self._inspector_log(f"  ... 還有 {len(issues) - 10} 個")
            self._inspector_log("")
            self._inspector_log("建議: 將 print() 改為 logger 或輸出到 sys.stderr", "warning")
        else:
            self._inspector_log("✓ 未在 src/tools/ 發現 print() 呼叫", "success")
        
        # 檢查 structlog 配置
        self._inspector_log("")
        self._inspector_log("=== 日誌配置檢查 ===", "header")
        
        logger_conf = PROJECT_ROOT / "src" / "observability" / "logger.py"
        if logger_conf.exists():
            content = logger_conf.read_text(encoding="utf-8")
            if "sys.stderr" in content:
                self._inspector_log("✓ structlog 已配置輸出到 sys.stderr", "success")
            else:
                self._inspector_log("⚠️ 未找到 sys.stderr 配置", "warning")
        
        self._inspector_log("")
        self._inspector_log("診斷完成。", "success")
    
    def _check_module_status(self) -> None:
        """檢查模組載入狀態。"""
        self.inspector_result.delete(1.0, tk.END)
        self._inspector_log("=== 模組載入狀態 ===", "header")
        self._inspector_log("")
        
        try:
            from src.tools import TOOL_REGISTRY
            from src.config import get_config
            config = get_config()
            
            for feature_name, module_path, register_func in TOOL_REGISTRY:
                enabled = getattr(config.features, feature_name, False)
                status_icon = "✓" if enabled else "✗"
                status_tag = "success" if enabled else None
                
                # 嘗試載入模組
                try:
                    import importlib
                    importlib.import_module(module_path)
                    load_status = "可載入"
                except Exception as e:
                    load_status = f"載入失敗: {str(e)[:30]}"
                    status_tag = "error"
                
                self._inspector_log(f"{status_icon} {feature_name}: {load_status}", status_tag)
            
            self._inspector_log("")
            self._inspector_log("診斷完成。", "success")
        except Exception as e:
            self._inspector_log(f"錯誤: {e}", "error")
    
    def _check_request_logs(self) -> None:
        """檢查請求日誌。"""
        self.inspector_result.delete(1.0, tk.END)
        self._inspector_log("=== 最近請求日誌 ===", "header")
        self._inspector_log("")
        
        log_file = PROJECT_ROOT / "logs" / "requests" / "requests.jsonl"
        
        if not log_file.exists():
            self._inspector_log("⚠️ 請求日誌檔案不存在", "warning")
            self._inspector_log(f"路徑: {log_file}")
            return
        
        try:
            with open(log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            if not lines:
                self._inspector_log("日誌檔案為空")
                return
            
            self._inspector_log(f"總記錄數: {len(lines)}")
            self._inspector_log("")
            self._inspector_log("最近 20 條記錄:")
            self._inspector_log("-" * 60)
            
            for line in lines[-20:]:
                try:
                    record = json.loads(line.strip())
                    ts = record.get("timestamp", "")[:19]
                    tool = record.get("tool_name", "N/A")
                    status = record.get("status", "N/A")
                    duration = record.get("duration_ms", 0)
                    
                    status_tag = "success" if status == "success" else "error"
                    self._inspector_log(f"{ts} | {tool:25} | {status:7} | {duration:.1f}ms", status_tag)
                except Exception:
                    pass
            
            self._inspector_log("")
            self._inspector_log("診斷完成。", "success")
        except Exception as e:
            self._inspector_log(f"錯誤: {e}", "error")
    
    def _test_response_format(self) -> None:
        """測試回傳格式。"""
        self.inspector_result.delete(1.0, tk.END)
        self._inspector_log("=== 回傳格式測試 ===", "header")
        self._inspector_log("")
        
        # 測試幾個工具的回傳格式
        try:
            # 測試 1: JSON 序列化
            import json
            test_data = {"status": "ok", "message": "test"}
            result = json.dumps(test_data, ensure_ascii=False)
            json.loads(result)  # 驗證可以反序列化
            self._inspector_log("✓ JSON 序列化/反序列化: 正常", "success")
        except Exception as e:
            self._inspector_log(f"✗ JSON 序列化錯誤: {e}", "error")
        
        # 測試 2: 檢查工具回傳類型
        self._inspector_log("")
        self._inspector_log("工具回傳類型檢查:")
        
        tools_dir = PROJECT_ROOT / "src" / "tools"
        for py_file in tools_dir.glob("*.py"):
            if py_file.name.startswith("_"):
                continue
            try:
                content = py_file.read_text(encoding="utf-8")
                # 簡單檢查是否有 return json.dumps
                if "return json.dumps" in content:
                    self._inspector_log(f"  ✓ {py_file.name}: 使用 json.dumps", "success")
                elif "async def" in content and "@mcp_server.tool" in content:
                    # 有工具但沒用 json.dumps
                    if "return f\"" in content or 'return "' in content:
                        self._inspector_log(f"  ⚠️ {py_file.name}: 可能有純字串回傳", "warning")
            except Exception:
                pass
        
        self._inspector_log("")
        self._inspector_log("診斷完成。", "success")

    def _on_request_click(self, event):
        """處理請求日誌點擊事件。"""
        item_id = self.req_tree.selection()
        if not item_id:
            return
        
        item = self.req_tree.item(item_id)
        if not item['tags']:
            return
        
        try:
            req = json.loads(item['tags'][0])
            
            # 建立詳情視窗
            top = tk.Toplevel(self.root)
            top.title(f"請求詳情 - {req.get('tool_name')}")
            top.geometry("600x500")
            
            text = scrolledtext.ScrolledText(top, font=("Consolas", 10))
            text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
            
            # 格式化顯示
            content = [
                f"工具: {req.get('tool_name')}",
                f"時間: {req.get('timestamp')}",
                f"狀態: {req.get('status')}",
                f"耗時: {req.get('duration_ms')} ms",
                "-" * 40,
                "參數 (Args):",
                json.dumps(req.get('args', []), indent=2, ensure_ascii=False),
                "",
                "參數 (Kwargs):",
                json.dumps(req.get('kwargs', {}), indent=2, ensure_ascii=False),
                "-" * 40,
            ]
            
            if req.get('status') == 'error':
                content.append(f"錯誤: {req.get('error')}")
            else:
                content.append("結果:")
                content.append(str(req.get('result', '')))
                
            text.insert(tk.END, "\n".join(content))
            text.configure(state='disabled')
            
        except Exception as e:
            messagebox.showerror("錯誤", f"無法解析請求資料: {e}")

    def _create_request_log_tab(self) -> None:
        """建立請求紀錄分頁。"""
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="📝 請求紀錄")
        
        # 工具列
        toolbar = ttk.Frame(tab)
        toolbar.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Button(toolbar, text="🔄 重新整理", command=self._refresh_request_logs).pack(side=tk.LEFT)
        ttk.Label(toolbar, text="點擊項目可查看詳細參數與結果", foreground="gray").pack(side=tk.RIGHT)
        
        # 列表
        columns = ("時間", "工具名稱", "耗時", "狀態")
        self.req_tree = ttk.Treeview(tab, columns=columns, show="headings", height=15)
        
        self.req_tree.heading("時間", text="時間")
        self.req_tree.heading("工具名稱", text="工具名稱")
        self.req_tree.heading("耗時", text="耗時")
        self.req_tree.heading("狀態", text="狀態")
        
        self.req_tree.column("時間", width=80)
        self.req_tree.column("工具名稱", width=200)
        self.req_tree.column("耗時", width=80, anchor=tk.E)
        self.req_tree.column("狀態", width=50, anchor=tk.CENTER)
        
        scrollbar = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=self.req_tree.yview)
        self.req_tree.configure(yscrollcommand=scrollbar.set)
        
        self.req_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 綁定點擊事件
        self.req_tree.bind("<Double-1>", self._on_request_click)
        
        self._refresh_request_logs()

    def _open_connection_logs(self) -> None:
        """開啟連線記錄目錄。"""
        conn_log_dir = PROJECT_ROOT / "logs" / "connections"
        conn_log_dir.mkdir(parents=True, exist_ok=True)
        os.startfile(str(conn_log_dir))

    def _create_diagnostic_tab(self) -> None:
        """建立系統自檢分頁。"""
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="🔍 系統自檢")
        
        # 說明
        ttk.Label(
            tab, text="檢查系統環境與模組狀態，確認各項功能是否正常運作。"
        ).pack(anchor=tk.W, pady=(0, 10))
        
        # 按鈕區
        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Button(
            btn_frame, text="🔄 執行自檢", command=self._run_diagnostic
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        self.diag_status = ttk.Label(btn_frame, text="")
        self.diag_status.pack(side=tk.LEFT)
        
        # 結果表格
        columns = ("項目", "狀態", "詳情")
        self.diag_tree = ttk.Treeview(tab, columns=columns, show="headings", height=15)
        
        self.diag_tree.heading("項目", text="檢查項目")
        self.diag_tree.heading("狀態", text="狀態")
        self.diag_tree.heading("詳情", text="詳情")
        
        self.diag_tree.column("項目", width=150)
        self.diag_tree.column("狀態", width=80, anchor=tk.CENTER)
        self.diag_tree.column("詳情", width=400)
        
        scrollbar = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=self.diag_tree.yview)
        self.diag_tree.configure(yscrollcommand=scrollbar.set)
        
        self.diag_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    def _create_error_tab(self) -> None:
        """建立錯誤報告分頁。"""
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="⚠️ 錯誤報告")
        
        # 按鈕區
        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Button(
            btn_frame, text="� 開啟報告目錄", command=self._open_error_dir
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            btn_frame, text="🗑️ 清除報告", command=self._clear_errors
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            btn_frame, text="💾 儲存報告", command=self._save_error_report
        ).pack(side=tk.LEFT)
        
        self.error_count_label = ttk.Label(btn_frame, text="錯誤數: 0")
        self.error_count_label.pack(side=tk.RIGHT)
        
        # 錯誤列表
        self.error_text = scrolledtext.ScrolledText(
            tab, height=20, font=("Consolas", 9),
            bg="#2d1515", fg="#ff9999", insertbackground="white"
        )
        self.error_text.pack(fill=tk.BOTH, expand=True)
        
        # 綁定點擊事件
        self.error_text.bind("<Double-Button-1>", self._on_error_double_click)
        
        self.error_text.insert(tk.END, "尚無錯誤報告。\n\n")
        self.error_text.insert(tk.END, "執行「系統自檢」後，錯誤會顯示在這裡。\n")
        self.error_text.insert(tk.END, "雙擊錯誤訊息可複製檔案路徑。")
    
    def _log(self, message: str) -> None:
        """添加日誌訊息。"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
    
    def _run_diagnostic(self) -> None:
        """執行系統自檢並存入 SQLite。"""
        import sqlite3
        import uuid
        
        self.diag_status.config(text="檢查中...", foreground="blue")
        self.root.update()
        
        # 清除舊結果
        for item in self.diag_tree.get_children():
            self.diag_tree.delete(item)
        
        # 執行檢查
        results = self.checker.run_all_checks()
        session_id = str(uuid.uuid4())[:8]
        
        # 儲存到 SQLite
        db_path = PROJECT_ROOT / "data" / "local.db"
        try:
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS diagnostic_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    check_name TEXT NOT NULL,
                    passed BOOLEAN,
                    status TEXT,
                    detail TEXT,
                    category TEXT
                )
            """)
            
            for result in results:
                cursor.execute("""
                    INSERT INTO diagnostic_results (session_id, check_name, passed, status, detail, category)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    session_id,
                    result.get("name"),
                    result.get("passed"),
                    result.get("status"),
                    result.get("detail"),
                    result.get("category", "general")
                ))
            
            conn.commit()
            conn.close()
        except Exception:
            pass  # 寫入失敗不影響 UI
        
        # 顯示結果
        passed_count = 0
        for result in results:
            tags = ()
            if result["passed"]:
                passed_count += 1
                tags = ("pass",)
            else:
                tags = ("fail",)
            
            self.diag_tree.insert("", tk.END, values=(
                result["name"],
                result["status"],
                result["detail"],
            ), tags=tags)
        
        # 設定標籤樣式
        self.diag_tree.tag_configure("pass", foreground="green")
        self.diag_tree.tag_configure("fail", foreground="red")
        
        # 更新狀態
        total = len(results)
        if passed_count == total:
            self.diag_status.config(text=f"✓ 全部通過 ({total}/{total})", foreground="green")
        else:
            self.diag_status.config(
                text=f"✗ {total - passed_count} 項失敗 ({passed_count}/{total})",
                foreground="red"
            )
        
        # 更新錯誤報告分頁
        self._update_error_display()
    
    def _update_error_display(self) -> None:
        """更新錯誤報告顯示。"""
        self.error_text.delete(1.0, tk.END)
        
        errors = self.checker.errors
        self.error_count_label.config(text=f"錯誤數: {len(errors)}")
        
        if not errors:
            self.error_text.insert(tk.END, "✓ 沒有發現錯誤！\n\n")
            self.error_text.insert(tk.END, "所有模組都正常運作。")
            return
        
        self.error_text.insert(tk.END, f"發現 {len(errors)} 個錯誤：\n\n")
        self.error_text.insert(tk.END, "=" * 60 + "\n\n")
        
        for i, error in enumerate(errors, 1):
            self.error_text.insert(tk.END, f"【錯誤 {i}】{error.category}\n")
            self.error_text.insert(tk.END, f"時間: {error.timestamp}\n")
            self.error_text.insert(tk.END, f"訊息: {error.message}\n")
            
            if error.file_path:
                self.error_text.insert(tk.END, f"檔案: {error.file_path}\n")
                self.error_text.insert(tk.END, f"行號: {error.line_number}\n")
            
            if error.suggestion:
                self.error_text.insert(tk.END, f"建議: {error.suggestion}\n")
            
            if error.traceback:
                self.error_text.insert(tk.END, "\n完整堆疊追蹤:\n")
                self.error_text.insert(tk.END, "-" * 40 + "\n")
                self.error_text.insert(tk.END, error.traceback)
            
            self.error_text.insert(tk.END, "\n" + "=" * 60 + "\n\n")
    
    def _save_error_report(self) -> None:
        """儲存錯誤報告。"""
        report_path = self.checker.save_error_reports()
        
        if report_path:
            messagebox.showinfo("成功", f"錯誤報告已儲存至:\n{report_path}")
            self._log(f"錯誤報告已儲存: {report_path}")
        else:
            messagebox.showinfo("提示", "沒有錯誤需要儲存。")
    
    def _open_error_dir(self) -> None:
        """開啟錯誤報告目錄。"""
        ERROR_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(ERROR_REPORTS_DIR))
    
    def _clear_errors(self) -> None:
        """清除錯誤報告。"""
        self.checker.errors.clear()
        self._update_error_display()
        self._log("錯誤報告已清除")
    
    def _on_error_double_click(self, event: Any) -> None:
        """雙擊錯誤訊息時複製檔案路徑。"""
        # 取得點擊位置的行
        index = self.error_text.index(f"@{event.x},{event.y}")
        line_start = self.error_text.index(f"{index} linestart")
        line_end = self.error_text.index(f"{index} lineend")
        line = self.error_text.get(line_start, line_end)
        
        # 檢查是否為檔案路徑行
        if line.startswith("檔案:"):
            path = line.replace("檔案:", "").strip()
            self.root.clipboard_clear()
            self.root.clipboard_append(path)
            messagebox.showinfo("已複製", f"已複製檔案路徑:\n{path}")
    
    def _get_env_vars(self) -> dict[str, str]:
        """獲取環境變數配置。"""
        env = os.environ.copy()
        env["MCP_READ_ONLY"] = "true" if self.var_read_only.get() else "false"
        env["FEATURE_DATABASE"] = "true" if self.var_feature_db.get() else "false"
        env["FEATURE_BROWSER"] = "true" if self.var_feature_browser.get() else "false"
        env["FEATURE_INFRASTRUCTURE"] = "true" if self.var_feature_infra.get() else "false"
        env["FEATURE_DEBUGGING"] = "true" if self.var_feature_debug.get() else "false"
        env["FEATURE_QUALITY"] = "true" if self.var_feature_quality.get() else "false"
        env["FEATURE_GIT"] = "true" if self.var_feature_git.get() else "false"
        env["FEATURE_SEARCH"] = "true" if self.var_feature_search.get() else "false"
        env["FEATURE_ITERATION"] = "true" if self.var_feature_iteration.get() else "false"
        env["BROWSER_HEADLESS"] = "true" if self.var_headless.get() else "false"
        return env
    
    def _start_server(self) -> None:
        """啟動伺服器。"""
        if self._running:
            return
        
        self._log("正在啟動伺服器...")
        
        try:
            env = self._get_env_vars()
            
            # 判斷是否為打包後的執行檔 (Frozen)
            if getattr(sys, 'frozen', False):
                # 如果是打包環境，直接呼叫自己的執行檔，並帶上 --stdio 參數
                cmd = [sys.executable, "--stdio"]
            else:
                # 開發環境，使用 python -m src.server
                cmd = [sys.executable, "-m", "src.server", "--stdio"]

            self._process = subprocess.Popen(
                cmd,
                cwd=str(PROJECT_ROOT),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            
            self._running = True
            self._update_status(True)
            
            log_thread = threading.Thread(target=self._read_logs, daemon=True)
            log_thread.start()
            
            self._log("伺服器已啟動 (stdio 模式)")
            self._log(f"執行指令: {' '.join(cmd)}")
            self._log("等待 MCP 客戶端連接...")
            
            # 記錄啟動事件到 SQLite
            self._log_server_event("start", "gui", self._process.pid, f"伺服器啟動 (PID: {self._process.pid})")
            
        except Exception as e:
            self._log(f"啟動失敗: {e}")
            messagebox.showerror("錯誤", f"無法啟動伺服器:\n{e}")
    
    def _stop_server(self) -> None:
        """停止伺服器。"""
        if not self._running or not self._process:
            return
        
        pid = self._process.pid
        self._log("正在停止伺服器...")
        
        try:
            self._process.terminate()
            self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._process.kill()
        
        self._process = None
        self._running = False
        self._update_status(False)
        self._log("伺服器已停止")
        
        # 記錄停止事件到 SQLite
        self._log_server_event("stop", "gui", pid, "伺服器停止")
    
    def _log_server_event(self, event_type: str, source: str, pid: int, message: str) -> None:
        """記錄伺服器事件到 SQLite。"""
        import sqlite3
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        try:
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS server_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    event_type TEXT,
                    source TEXT,
                    pid INTEGER,
                    message TEXT,
                    extra_data TEXT
                )
            """)
            
            cursor.execute("""
                INSERT INTO server_events (event_type, source, pid, message)
                VALUES (?, ?, ?, ?)
            """, (event_type, source, pid, message))
            
            conn.commit()
            conn.close()
        except Exception:
            pass  # 寫入失敗不影響主流程
    
    def _read_logs(self) -> None:
        """讀取伺服器輸出。"""
        if not self._process or not self._process.stdout:
            return
        
        try:
            for line in self._process.stdout:
                if not self._running:
                    break
                self.root.after(0, lambda ln=line: self._log(ln.strip()))
        except Exception:
            pass
    
    def _update_status(self, running: bool) -> None:
        """更新狀態顯示。"""
        if running:
            self.status_label.config(text="● 運行中", foreground="green")
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
        else:
            self.status_label.config(text="● 已停止", foreground="gray")
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
    
    def _copy_mcp_config(self) -> None:
        """複製 MCP 客戶端配置（含自動偵測的 Python 路徑）。"""
        # 使用當前 Python 解釋器路徑，確保跨環境兼容
        python_path = Path(sys.executable).as_posix()
        project_path = PROJECT_ROOT.as_posix()
        
        # 根據運行模式決定參數
        if getattr(sys, 'frozen', False):
            # 打包模式：EXE 直接接受參數
            args = ["--stdio"]
        else:
            # 開發模式：標準模組調用
            args = ["-m", "src.server", "--stdio"]
        
        # 建構配置（包含 PYTHONPATH 環境變數，解決 cwd 不生效的問題）
        config = json.dumps({
            "mcpServers": {
                "agent-runtime-mcp": {
                    "command": python_path,
                    "args": args,
                    "cwd": project_path,
                    "env": {
                        "PYTHONPATH": project_path
                    }
                }
            }
        }, indent=2, ensure_ascii=False)
        
        self.root.clipboard_clear()
        self.root.clipboard_append(config)
        self._log(f"MCP 配置已複製 (Python: {python_path})")
        messagebox.showinfo("成功", f"配置已複製！\n\nPython 路徑：{python_path}\n專案路徑：{project_path}")
    
    def _on_closing(self) -> None:
        """處理視窗關閉事件。"""
        if self._running:
            if messagebox.askokcancel("確認", "伺服器正在運行，確定要關閉嗎？"):
                self._stop_server()
                self.root.destroy()
        else:
            self.root.destroy()

    ###
    # [UI Features - Database Management Tab]
    ###
    # 資料庫管理分頁邏輯
    def _create_database_tab(self) -> None:
        """建立資料庫管理分頁。"""
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="📊 資料庫")
        
        # 主分割視窗 (左右分割)
        paned = tk.PanedWindow(tab, orient=tk.HORIZONTAL, sashrelief=tk.RAISED)
        paned.pack(fill=tk.BOTH, expand=True)
        
        # === 左側：資料表列表 + 遷移狀態 ===
        left_frame = ttk.Frame(paned)
        paned.add(left_frame, width=250)
        
        # 資料表區
        table_frame = ttk.LabelFrame(left_frame, text="資料表", padding=5)
        table_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 5))
        
        self.db_table_tree = ttk.Treeview(table_frame, columns=("rows",), show="tree headings", height=10)
        self.db_table_tree.heading("#0", text="資料表名稱")
        self.db_table_tree.heading("rows", text="筆數")
        self.db_table_tree.column("#0", width=150)
        self.db_table_tree.column("rows", width=60, anchor=tk.E)
        
        table_scroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.db_table_tree.yview)
        self.db_table_tree.configure(yscrollcommand=table_scroll.set)
        
        self.db_table_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        table_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.db_table_tree.bind("<<TreeviewSelect>>", self._on_table_select)
        
        # 遷移狀態區
        migration_frame = ttk.LabelFrame(left_frame, text="遷移狀態", padding=5)
        migration_frame.pack(fill=tk.X, pady=(0, 5))
        
        self.migration_status_label = ttk.Label(migration_frame, text="載入中...", foreground="gray")
        self.migration_status_label.pack(anchor=tk.W)
        
        migration_btn_frame = ttk.Frame(migration_frame)
        migration_btn_frame.pack(fill=tk.X, pady=(5, 0))
        
        ttk.Button(migration_btn_frame, text="執行遷移", command=self._run_migrations).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(migration_btn_frame, text="重新整理", command=self._refresh_database_info).pack(side=tk.LEFT)
        
        # 維護功能區
        maintain_frame = ttk.LabelFrame(left_frame, text="維護", padding=5)
        maintain_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Button(maintain_frame, text="🧹 清理舊資料", command=self._cleanup_old_data).pack(fill=tk.X, pady=(0, 3))
        ttk.Button(maintain_frame, text="📊 統計報告", command=self._show_statistics).pack(fill=tk.X)
        
        # 匯出區
        export_frame = ttk.LabelFrame(left_frame, text="匯出", padding=5)
        export_frame.pack(fill=tk.X)
        
        self.export_format_var = tk.StringVar(value="csv")
        ttk.Radiobutton(export_frame, text="CSV", variable=self.export_format_var, value="csv").pack(side=tk.LEFT)
        ttk.Radiobutton(export_frame, text="JSON", variable=self.export_format_var, value="json").pack(side=tk.LEFT, padx=(10, 0))
        ttk.Button(export_frame, text="匯出", command=self._export_selected_table).pack(side=tk.RIGHT)
        
        # === 右側：資料預覽 + SQL 查詢 ===
        right_frame = ttk.Frame(paned)
        paned.add(right_frame)
        
        # 上方：資料預覽
        preview_frame = ttk.LabelFrame(right_frame, text="資料預覽", padding=5)
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 5))
        
        # 資料表格 (動態欄位)
        self.db_data_tree = ttk.Treeview(preview_frame, show="headings", height=12)
        
        data_scroll_y = ttk.Scrollbar(preview_frame, orient=tk.VERTICAL, command=self.db_data_tree.yview)
        data_scroll_x = ttk.Scrollbar(preview_frame, orient=tk.HORIZONTAL, command=self.db_data_tree.xview)
        self.db_data_tree.configure(yscrollcommand=data_scroll_y.set, xscrollcommand=data_scroll_x.set)
        
        data_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        data_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.db_data_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 下方：SQL 查詢
        sql_frame = ttk.LabelFrame(right_frame, text="SQL 查詢", padding=5)
        sql_frame.pack(fill=tk.X)
        
        self.sql_entry = ttk.Entry(sql_frame, font=("Consolas", 10))
        self.sql_entry.pack(fill=tk.X, pady=(0, 5))
        self.sql_entry.insert(0, "SELECT * FROM _migration_history")
        self.sql_entry.bind("<Return>", lambda e: self._execute_sql_query())
        
        sql_btn_frame = ttk.Frame(sql_frame)
        sql_btn_frame.pack(fill=tk.X)
        
        ttk.Button(sql_btn_frame, text="執行查詢", command=self._execute_sql_query).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(sql_btn_frame, text="清空", command=lambda: self.sql_entry.delete(0, tk.END)).pack(side=tk.LEFT)
        
        self.sql_result_label = ttk.Label(sql_btn_frame, text="", foreground="gray")
        self.sql_result_label.pack(side=tk.RIGHT)
        
        # 初始載入
        self.root.after(500, self._refresh_database_info)
    
    def _refresh_database_info(self) -> None:
        """重新整理資料庫資訊。"""
        import sqlite3
        
        # 清空表格
        for item in self.db_table_tree.get_children():
            self.db_table_tree.delete(item)
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        
        if not db_path.exists():
            self.db_table_tree.insert("", tk.END, text="(資料庫不存在)", values=("--",))
            self.migration_status_label.config(text="資料庫不存在", foreground="red")
            return
        
        try:
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            
            # 取得所有資料表
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
            tables = cursor.fetchall()
            
            for (table_name,) in tables:
                # 取得筆數
                cursor.execute(f"SELECT COUNT(*) FROM [{table_name}]")
                count = cursor.fetchone()[0]
                self.db_table_tree.insert("", tk.END, text=table_name, values=(count,))
            
            # 遷移狀態
            try:
                cursor.execute("SELECT COUNT(*) FROM _migration_history")
                applied_count = cursor.fetchone()[0]
                
                # 掃描遷移目錄
                migrations_dir = PROJECT_ROOT / "data" / "migrations"
                if migrations_dir.exists():
                    total_files = len([f for f in migrations_dir.glob("*.sql") if not f.stem.endswith(".down")])
                    pending = total_files - applied_count
                    
                    if pending > 0:
                        self.migration_status_label.config(
                            text=f"✓ {applied_count} 已執行 | ⏳ {pending} 待處理",
                            foreground="orange"
                        )
                    else:
                        self.migration_status_label.config(
                            text=f"✓ {applied_count} 已執行 | 全部完成",
                            foreground="green"
                        )
                else:
                    self.migration_status_label.config(text=f"✓ {applied_count} 已執行", foreground="green")
            except Exception:
                self.migration_status_label.config(text="遷移表不存在", foreground="gray")
            
            conn.close()
        except Exception as e:
            self.migration_status_label.config(text=f"錯誤: {e}", foreground="red")
    
    def _on_table_select(self, event) -> None:
        """資料表選擇事件。"""
        import sqlite3
        
        selection = self.db_table_tree.selection()
        if not selection:
            return
        
        table_name = self.db_table_tree.item(selection[0])["text"]
        if table_name.startswith("("):
            return
        
        # 清空現有資料
        for item in self.db_data_tree.get_children():
            self.db_data_tree.delete(item)
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        
        try:
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # 取得資料 (限制 100 筆)
            cursor.execute(f"SELECT * FROM [{table_name}] LIMIT 100")
            rows = cursor.fetchall()
            
            if rows:
                # 設定欄位
                columns = rows[0].keys()
                self.db_data_tree["columns"] = list(columns)
                
                for col in columns:
                    self.db_data_tree.heading(col, text=col)
                    self.db_data_tree.column(col, width=100, minwidth=50)
                
                # 填入資料
                for row in rows:
                    values = [str(v)[:50] if v is not None else "" for v in row]
                    self.db_data_tree.insert("", tk.END, values=values)
            else:
                self.db_data_tree["columns"] = ("message",)
                self.db_data_tree.heading("message", text="訊息")
                self.db_data_tree.insert("", tk.END, values=("(無資料)",))
            
            conn.close()
        except Exception as e:
            self.db_data_tree["columns"] = ("error",)
            self.db_data_tree.heading("error", text="錯誤")
            self.db_data_tree.insert("", tk.END, values=(str(e),))
    
    def _execute_sql_query(self) -> None:
        """執行 SQL 查詢。"""
        import sqlite3
        
        query = self.sql_entry.get().strip()
        if not query:
            return
        
        # 清空現有資料
        for item in self.db_data_tree.get_children():
            self.db_data_tree.delete(item)
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        
        try:
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(query)
            
            if query.upper().strip().startswith("SELECT"):
                rows = cursor.fetchall()
                
                if rows:
                    columns = rows[0].keys()
                    self.db_data_tree["columns"] = list(columns)
                    
                    for col in columns:
                        self.db_data_tree.heading(col, text=col)
                        self.db_data_tree.column(col, width=100, minwidth=50)
                    
                    for row in rows:
                        values = [str(v)[:50] if v is not None else "" for v in row]
                        self.db_data_tree.insert("", tk.END, values=values)
                    
                    self.sql_result_label.config(text=f"✓ {len(rows)} 筆結果", foreground="green")
                else:
                    self.db_data_tree["columns"] = ("message",)
                    self.db_data_tree.heading("message", text="訊息")
                    self.db_data_tree.insert("", tk.END, values=("(無結果)",))
                    self.sql_result_label.config(text="查詢完成，無結果", foreground="gray")
            else:
                conn.commit()
                affected = cursor.rowcount
                self.sql_result_label.config(text=f"✓ 影響 {affected} 筆", foreground="green")
                self._refresh_database_info()
            
            conn.close()
        except Exception as e:
            self.sql_result_label.config(text=f"✗ {str(e)[:40]}", foreground="red")
    
    def _run_migrations(self) -> None:
        """執行待處理遷移。"""
        import sqlite3
        
        migrations_dir = PROJECT_ROOT / "data" / "migrations"
        db_path = PROJECT_ROOT / "data" / "local.db"
        
        if not migrations_dir.exists():
            messagebox.showwarning("警告", "遷移目錄不存在")
            return
        
        try:
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            
            # 取得已執行的遷移
            try:
                cursor.execute("SELECT migration_id FROM _migration_history")
                applied = {row[0] for row in cursor.fetchall()}
            except Exception:
                applied = set()
            
            # 找出待處理遷移
            pending = []
            for f in sorted(migrations_dir.glob("*.sql")):
                if f.stem.endswith(".down"):
                    continue
                if f.stem not in applied:
                    pending.append(f)
            
            if not pending:
                messagebox.showinfo("提示", "沒有待處理的遷移")
                return
            
            # 執行遷移
            executed = 0
            for migration_file in pending:
                content = migration_file.read_text(encoding="utf-8")
                statements = [s.strip() for s in content.split(";") if s.strip() and not s.strip().startswith("--")]
                
                for stmt in statements:
                    cursor.execute(stmt)
                
                # 記錄遷移
                cursor.execute(
                    "INSERT INTO _migration_history (migration_id, checksum) VALUES (?, ?)",
                    (migration_file.stem, "gui")
                )
                executed += 1
            
            conn.commit()
            conn.close()
            
            messagebox.showinfo("成功", f"成功執行 {executed} 個遷移")
            self._refresh_database_info()
        except Exception as e:
            messagebox.showerror("錯誤", f"遷移失敗: {e}")
    
    def _cleanup_old_data(self) -> None:
        """清理舊資料 (30 天前的日誌)。"""
        import sqlite3
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        if not db_path.exists():
            messagebox.showwarning("警告", "資料庫不存在")
            return
        
        if not messagebox.askyesno("確認", "確定要清理 30 天前的請求日誌和 90 天前的伺服器事件嗎？"):
            return
        
        try:
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            
            # 清理請求日誌 (30 天)
            cursor.execute("DELETE FROM request_logs WHERE timestamp < datetime('now', '-30 days')")
            request_deleted = cursor.rowcount
            
            # 清理伺服器事件 (90 天)
            cursor.execute("DELETE FROM server_events WHERE timestamp < datetime('now', '-90 days')")
            event_deleted = cursor.rowcount
            
            # 清理診斷結果 (30 天)
            cursor.execute("DELETE FROM diagnostic_results WHERE timestamp < datetime('now', '-30 days')")
            diag_deleted = cursor.rowcount
            
            conn.commit()
            
            # VACUUM 優化資料庫大小
            cursor.execute("VACUUM")
            conn.close()
            
            messagebox.showinfo("清理完成", 
                f"已刪除：\n"
                f"- 請求日誌：{request_deleted} 筆\n"
                f"- 伺服器事件：{event_deleted} 筆\n"
                f"- 診斷結果：{diag_deleted} 筆\n\n"
                f"資料庫已優化。"
            )
            self._refresh_database_info()
            
        except Exception as e:
            messagebox.showerror("錯誤", f"清理失敗: {e}")
    
    def _show_statistics(self) -> None:
        """顯示統計報告。"""
        import sqlite3
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        if not db_path.exists():
            messagebox.showwarning("警告", "資料庫不存在")
            return
        
        try:
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            
            report_lines = ["=== 📊 MCP 伺服器統計報告 ===\n"]
            
            # 檢查 request_logs 表是否存在
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='request_logs'")
            has_request_logs = cursor.fetchone() is not None
            
            # 總請求統計
            if has_request_logs:
                cursor.execute("SELECT COUNT(*), SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) FROM request_logs")
                row = cursor.fetchone()
                total_requests = row[0] or 0
                success_count = row[1] or 0
                success_rate = (success_count / total_requests * 100) if total_requests > 0 else 0
                
                report_lines.append("【請求統計】")
                report_lines.append(f"  總請求數：{total_requests}")
                report_lines.append(f"  成功率：{success_rate:.1f}%\n")
            else:
                report_lines.append("【請求統計】")
                report_lines.append("  ⚠️ request_logs 表尚未建立")
                report_lines.append("  請先執行遷移 002_create_logging_tables\n")
            
            # 以下查詢都需要 request_logs 表
            if has_request_logs:
                # 今日統計
                cursor.execute("""
                    SELECT COUNT(*), SUM(CASE WHEN status='success' THEN 1 ELSE 0 END)
                    FROM request_logs 
                    WHERE date(timestamp) = date('now')
                """)
                row = cursor.fetchone()
                today_requests = row[0] or 0
                today_success = row[1] or 0
                report_lines.append("【今日統計】")
                report_lines.append(f"  今日請求：{today_requests}")
                report_lines.append(f"  今日成功：{today_success}\n")
                
                # 響應時間統計
                cursor.execute("""
                    SELECT 
                        ROUND(AVG(duration_ms), 2),
                        ROUND(MIN(duration_ms), 2),
                        ROUND(MAX(duration_ms), 2)
                    FROM request_logs 
                    WHERE duration_ms IS NOT NULL AND duration_ms > 0
                """)
                row = cursor.fetchone()
                if row[0]:
                    report_lines.append("【響應時間】")
                    report_lines.append(f"  平均：{row[0]} ms")
                    report_lines.append(f"  最快：{row[1]} ms")
                    report_lines.append(f"  最慢：{row[2]} ms\n")
                
                # 最常用工具 TOP 5
                cursor.execute("""
                    SELECT tool_name, COUNT(*) as cnt, ROUND(AVG(duration_ms), 1) as avg_ms
                    FROM request_logs 
                    GROUP BY tool_name 
                    ORDER BY cnt DESC 
                    LIMIT 5
                """)
                rows = cursor.fetchall()
                
                if rows:
                    report_lines.append("【最常用工具 TOP 5】")
                    for i, row in enumerate(rows, 1):
                        avg_time = f" ({row[2]}ms)" if row[2] else ""
                        report_lines.append(f"  {i}. {row[0]}: {row[1]} 次{avg_time}")
                    report_lines.append("")
                
                # 高錯誤率工具
                cursor.execute("""
                    SELECT tool_name, 
                           COUNT(*) as total,
                           SUM(CASE WHEN status='error' THEN 1 ELSE 0 END) as errors
                    FROM request_logs 
                    GROUP BY tool_name 
                    HAVING errors > 0
                    ORDER BY errors DESC
                    LIMIT 5
                """)
                rows = cursor.fetchall()
                
                if rows:
                    report_lines.append("【高錯誤率工具】")
                    for row in rows:
                        error_rate = row[2] / row[1] * 100
                        report_lines.append(f"  {row[0]}: {row[2]}/{row[1]} ({error_rate:.1f}%)")
                    report_lines.append("")
                
                # 慢速工具 (>500ms)
                cursor.execute("""
                    SELECT tool_name, ROUND(AVG(duration_ms), 1) as avg_ms
                    FROM request_logs 
                    WHERE duration_ms IS NOT NULL
                    GROUP BY tool_name 
                    HAVING avg_ms > 500
                    ORDER BY avg_ms DESC
                    LIMIT 5
                """)
                rows = cursor.fetchall()
                
                if rows:
                    report_lines.append("【慢速工具 (>500ms)】")
                    for row in rows:
                        report_lines.append(f"  {row[0]}: {row[1]} ms")
                    report_lines.append("")
            
            # 連線統計
            cursor.execute("SELECT COUNT(DISTINCT client_name), COUNT(*) FROM connection_logs")
            row = cursor.fetchone()
            report_lines.append("【連線統計】")
            report_lines.append(f"  不同客戶端：{row[0] or 0}")
            report_lines.append(f"  總連線次數：{row[1] or 0}\n")
            
            conn.close()
            
            # 顯示在對話框
            report_text = "\n".join(report_lines)
            
            # 建立彈出視窗
            stats_win = tk.Toplevel(self.root)
            stats_win.title("統計報告")
            stats_win.geometry("450x550")
            stats_win.transient(self.root)
            
            text_widget = tk.Text(stats_win, font=("Consolas", 10), wrap=tk.WORD)
            text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
            text_widget.insert(tk.END, report_text)
            text_widget.config(state=tk.DISABLED)
            
            ttk.Button(stats_win, text="關閉", command=stats_win.destroy).pack(pady=10)
            
        except Exception as e:
            messagebox.showerror("錯誤", f"無法生成統計: {e}")
    
    def _export_selected_table(self) -> None:
        """匯出選中的資料表。"""
        import csv
        import sqlite3
        from tkinter import filedialog
        
        selection = self.db_table_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "請先選擇一個資料表")
            return
        
        table_name = self.db_table_tree.item(selection[0])["text"]
        if table_name.startswith("("):
            return
        
        export_format = self.export_format_var.get()
        ext = "csv" if export_format == "csv" else "json"
        
        filepath = filedialog.asksaveasfilename(
            initialfile=f"{table_name}.{ext}",
            defaultextension=f".{ext}",
            filetypes=[(f"{ext.upper()} Files", f"*.{ext}"), ("All Files", "*.*")]
        )
        
        if not filepath:
            return
        
        db_path = PROJECT_ROOT / "data" / "local.db"
        
        try:
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(f"SELECT * FROM [{table_name}]")
            rows = cursor.fetchall()
            
            if export_format == "csv":
                with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
                    if rows:
                        writer = csv.writer(f)
                        writer.writerow(rows[0].keys())
                        for row in rows:
                            writer.writerow(list(row))
            else:
                with open(filepath, "w", encoding="utf-8") as f:
                    data = [dict(row) for row in rows]
                    json.dump(data, f, ensure_ascii=False, indent=2, default=str)
            
            conn.close()
            messagebox.showinfo("成功", f"已匯出 {len(rows)} 筆資料至:\n{filepath}")
        except Exception as e:
            messagebox.showerror("錯誤", f"匯出失敗: {e}")

    ###
    # [UI Features - Plugin Tab]
    ###
    # Plugin 管理分頁：掃描、檢視已安裝 plugin 的 metadata 與權限聲明
    def _create_plugin_tab(self) -> None:
        """建立 Plugin 管理分頁。

        左側 Treeview 列出 plugins/ 目錄下所有含 plugin.yaml 的 plugin，
        右側顯示選中 plugin 的詳細 metadata；工具列提供掃描與開啟目錄功能。
        """
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="🧩 Plugin 管理")

        # === 工具列 ===
        toolbar_frame = ttk.Frame(tab)
        toolbar_frame.pack(fill=tk.X, pady=(0, 8))

        ttk.Button(
            toolbar_frame,
            text="🔍 掃描 Plugins",
            command=self._scan_plugins,
        ).pack(side=tk.LEFT, padx=(0, 8))

        ttk.Button(
            toolbar_frame,
            text="📂 開啟 Plugins 目錄",
            command=self._open_plugins_directory,
        ).pack(side=tk.LEFT)

        self.plugin_scan_status_label = ttk.Label(
            toolbar_frame, text="", foreground="gray"
        )
        self.plugin_scan_status_label.pack(side=tk.RIGHT)

        # === 主分割視窗（左右） ===
        plugin_paned = tk.PanedWindow(tab, orient=tk.HORIZONTAL, sashrelief=tk.RAISED)
        plugin_paned.pack(fill=tk.BOTH, expand=True)

        # --- 左側：Plugin 列表 ---
        left_frame = ttk.Frame(plugin_paned)
        plugin_paned.add(left_frame, width=260)

        list_frame = ttk.LabelFrame(left_frame, text="已安裝 Plugins", padding=5)
        list_frame.pack(fill=tk.BOTH, expand=True)

        list_columns = ("version", "status")
        self.plugin_tree = ttk.Treeview(
            list_frame,
            columns=list_columns,
            show="tree headings",
            height=18,
        )
        self.plugin_tree.heading("#0", text="名稱")
        self.plugin_tree.heading("version", text="版本")
        self.plugin_tree.heading("status", text="狀態")
        self.plugin_tree.column("#0", width=140)
        self.plugin_tree.column("version", width=70, anchor=tk.CENTER)
        self.plugin_tree.column("status", width=70, anchor=tk.CENTER)

        plugin_list_scroll = ttk.Scrollbar(
            list_frame, orient=tk.VERTICAL, command=self.plugin_tree.yview
        )
        self.plugin_tree.configure(yscrollcommand=plugin_list_scroll.set)
        self.plugin_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        plugin_list_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.plugin_tree.bind("<<TreeviewSelect>>", self._on_plugin_select)

        # --- 右側：Plugin 詳情 ---
        right_frame = ttk.Frame(plugin_paned)
        plugin_paned.add(right_frame)

        # 基本資訊區
        info_frame = ttk.LabelFrame(right_frame, text="Plugin 詳情", padding=8)
        info_frame.pack(fill=tk.X, pady=(0, 6))

        info_grid = ttk.Frame(info_frame)
        info_grid.pack(fill=tk.X)

        field_labels = [
            ("名稱", "plugin_detail_name"),
            ("版本", "plugin_detail_version"),
            ("描述", "plugin_detail_description"),
            ("入口點", "plugin_detail_entry_point"),
        ]
        for row_index, (label_text, attr_name) in enumerate(field_labels):
            ttk.Label(
                info_grid,
                text=f"{label_text}:",
                font=("Segoe UI", 9, "bold"),
            ).grid(row=row_index, column=0, sticky=tk.NW, pady=2)
            value_label = ttk.Label(info_grid, text="—", wraplength=380, justify=tk.LEFT)
            value_label.grid(row=row_index, column=1, sticky=tk.W, padx=(10, 0), pady=2)
            setattr(self, attr_name, value_label)

        # 權限聲明區
        perms_frame = ttk.LabelFrame(right_frame, text="權限聲明", padding=8)
        perms_frame.pack(fill=tk.X, pady=(0, 6))

        self.plugin_detail_permissions = ttk.Label(
            perms_frame, text="—", wraplength=400, justify=tk.LEFT
        )
        self.plugin_detail_permissions.pack(anchor=tk.W)

        # plugin.yaml 原始內容區
        yaml_frame = ttk.LabelFrame(right_frame, text="plugin.yaml 原始內容", padding=5)
        yaml_frame.pack(fill=tk.BOTH, expand=True)

        self.plugin_yaml_text = scrolledtext.ScrolledText(
            yaml_frame,
            height=12,
            font=("Consolas", 9),
            state=tk.DISABLED,
            wrap=tk.NONE,
        )
        self.plugin_yaml_text.pack(fill=tk.BOTH, expand=True)

        # 初始掃描
        self.root.after(300, self._scan_plugins)

    def _scan_plugins(self) -> None:
        """掃描 plugins/ 目錄，將結果填入 Treeview。

        掃描邏輯：遍歷 plugins/ 下每個子目錄，若含 plugin.yaml 則視為有效
        plugin 並解析其 metadata。目錄不存在或為空皆安全處理。
        """
        import yaml as _yaml

        plugins_root = PROJECT_ROOT / "plugins"

        for item in self.plugin_tree.get_children():
            self.plugin_tree.delete(item)

        self._clear_plugin_detail_panel()

        if not plugins_root.exists():
            self.plugin_scan_status_label.config(
                text="plugins/ 目錄不存在", foreground="orange"
            )
            return

        found_count = 0
        for plugin_dir in sorted(plugins_root.iterdir()):
            if not plugin_dir.is_dir():
                continue

            manifest_path = plugin_dir / "plugin.yaml"
            if not manifest_path.exists():
                continue

            try:
                with open(manifest_path, "r", encoding="utf-8") as fh:
                    data = _yaml.safe_load(fh) or {}
            except Exception as parse_error:
                self.plugin_tree.insert(
                    "",
                    tk.END,
                    text=plugin_dir.name,
                    values=("N/A", "解析失敗"),
                    tags=("error",),
                )
                self.plugin_tree.tag_configure("error", foreground="red")
                continue

            plugin_name = data.get("name", plugin_dir.name)
            plugin_version = data.get("version", "N/A")
            entry_point = data.get("entry_point", "")
            entry_exists = (plugin_dir / entry_point).exists() if entry_point else False
            status_text = "已就緒" if entry_exists else "入口缺失"

            self.plugin_tree.insert(
                "",
                tk.END,
                iid=str(manifest_path),
                text=plugin_name,
                values=(plugin_version, status_text),
            )
            found_count += 1

        status_msg = f"共找到 {found_count} 個 plugin" if found_count > 0 else "未找到任何 plugin"
        self.plugin_scan_status_label.config(text=status_msg, foreground="gray")

    def _on_plugin_select(self, _event: tk.Event) -> None:
        """Treeview 選擇變更時，載入選中 plugin 的詳情到右側面板。"""
        import yaml as _yaml

        selected = self.plugin_tree.selection()
        if not selected:
            return

        manifest_path = Path(selected[0])
        if not manifest_path.exists():
            self._clear_plugin_detail_panel()
            return

        try:
            with open(manifest_path, "r", encoding="utf-8") as fh:
                raw_yaml = fh.read()
            data = _yaml.safe_load(raw_yaml) or {}
        except Exception as read_error:
            self._clear_plugin_detail_panel()
            self.plugin_detail_name.config(text=f"讀取失敗: {read_error}", foreground="red")
            return

        self.plugin_detail_name.config(text=data.get("name", "—"), foreground="black")
        self.plugin_detail_version.config(text=data.get("version", "—"))
        self.plugin_detail_description.config(text=data.get("description", "—"))
        self.plugin_detail_entry_point.config(text=data.get("entry_point", "—"))

        permissions = data.get("permissions", [])
        if permissions:
            perm_lines = [
                f"• {perm.get('scope', '?')}: {perm.get('reason', '')}"
                for perm in permissions
                if isinstance(perm, dict)
            ]
            self.plugin_detail_permissions.config(text="\n".join(perm_lines))
        else:
            self.plugin_detail_permissions.config(text="（無權限聲明）")

        self.plugin_yaml_text.config(state=tk.NORMAL)
        self.plugin_yaml_text.delete("1.0", tk.END)
        self.plugin_yaml_text.insert("1.0", raw_yaml)
        self.plugin_yaml_text.config(state=tk.DISABLED)

    def _clear_plugin_detail_panel(self) -> None:
        """清空右側詳情面板，恢復至預設佔位狀態。"""
        for attr_name in (
            "plugin_detail_name",
            "plugin_detail_version",
            "plugin_detail_description",
            "plugin_detail_entry_point",
            "plugin_detail_permissions",
        ):
            label = getattr(self, attr_name, None)
            if label is not None:
                label.config(text="—", foreground="black")

        yaml_text = getattr(self, "plugin_yaml_text", None)
        if yaml_text is not None:
            yaml_text.config(state=tk.NORMAL)
            yaml_text.delete("1.0", tk.END)
            yaml_text.config(state=tk.DISABLED)

    def _open_plugins_directory(self) -> None:
        """用系統檔案管理器開啟 plugins/ 目錄。

        目錄不存在時提示用戶，而非靜默失敗。
        """
        plugins_root = PROJECT_ROOT / "plugins"

        if not plugins_root.exists():
            messagebox.showinfo(
                "提示",
                f"plugins/ 目錄不存在：\n{plugins_root}\n\n請先建立該目錄並放入 plugin。",
            )
            return

        try:
            if sys.platform == "win32":
                os.startfile(str(plugins_root))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(plugins_root)])
            else:
                subprocess.Popen(["xdg-open", str(plugins_root)])
        except Exception as open_error:
            messagebox.showerror("錯誤", f"無法開啟目錄：{open_error}")

    ###
    # [UI Features - Governance Audit Tab]
    ###
    # 治理審計檢視器分頁邏輯
    def _create_governance_tab(self) -> None:
        """建立治理審計檢視器分頁。

        上半部：Treeview 顯示審計日誌列表（timestamp / tool_name / action / score / rule_id）。
        下半部：選中條目後顯示 CoachingResponse 詳情，支援 compact / full 切換。
        工具列：刷新、Compact 模式切換、清除歷史。
        """
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="🛡️ 治理審計")

        # --- 工具列 ---
        toolbar = ttk.Frame(tab)
        toolbar.pack(fill=tk.X, pady=(0, 5))

        ttk.Button(
            toolbar, text="🔄 刷新", command=self._refresh_governance_log
        ).pack(side=tk.LEFT, padx=(0, 5))

        self.var_governance_compact = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            toolbar,
            text="Compact 模式",
            variable=self.var_governance_compact,
            command=self._on_governance_selection_changed,
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            toolbar, text="🗑️ 清除歷史", command=self._clear_governance_log
        ).pack(side=tk.LEFT, padx=(0, 10))

        self.governance_count_label = ttk.Label(toolbar, text="共 0 筆記錄", foreground="gray")
        self.governance_count_label.pack(side=tk.RIGHT)

        # --- 垂直分割 ---
        paned = ttk.PanedWindow(tab, orient=tk.VERTICAL)
        paned.pack(fill=tk.BOTH, expand=True)

        # --- 上半部：審計列表 ---
        list_frame = ttk.LabelFrame(paned, text="審計日誌", padding=5)
        paned.add(list_frame, weight=1)

        audit_columns = ("時間", "工具名稱", "動作", "分數", "規則 ID", "治理模式")
        self.governance_tree = ttk.Treeview(
            list_frame, columns=audit_columns, show="headings", height=10
        )

        self.governance_tree.heading("時間", text="時間")
        self.governance_tree.heading("工具名稱", text="工具名稱")
        self.governance_tree.heading("動作", text="動作")
        self.governance_tree.heading("分數", text="分數")
        self.governance_tree.heading("規則 ID", text="規則 ID")
        self.governance_tree.heading("治理模式", text="治理模式")

        self.governance_tree.column("時間", width=140)
        self.governance_tree.column("工具名稱", width=160)
        self.governance_tree.column("動作", width=80, anchor=tk.CENTER)
        self.governance_tree.column("分數", width=60, anchor=tk.CENTER)
        self.governance_tree.column("規則 ID", width=120)
        self.governance_tree.column("治理模式", width=80, anchor=tk.CENTER)

        audit_scrollbar = ttk.Scrollbar(
            list_frame, orient=tk.VERTICAL, command=self.governance_tree.yview
        )
        self.governance_tree.configure(yscrollcommand=audit_scrollbar.set)
        self.governance_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        audit_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 標籤顏色：allow=綠、deny=紅、approve=橙
        self.governance_tree.tag_configure("allow", foreground="#006400")
        self.governance_tree.tag_configure("deny", foreground="#8b0000")
        self.governance_tree.tag_configure("approve", foreground="#cc6600")

        self.governance_tree.bind("<<TreeviewSelect>>", self._on_governance_selection_changed)

        # --- 下半部：詳情面板 ---
        detail_frame = ttk.LabelFrame(paned, text="CoachingResponse 詳情", padding=5)
        paned.add(detail_frame, weight=1)

        self.governance_detail_text = scrolledtext.ScrolledText(
            detail_frame,
            font=("Consolas", 9),
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="white",
            state=tk.DISABLED,
        )
        self.governance_detail_text.pack(fill=tk.BOTH, expand=True)

        # 初始載入
        self._refresh_governance_log()

    def _get_policy_manager_safely(self):
        """取得 PolicyManager 單例，載入失敗時回傳 None。"""
        try:
            from src.policy.manager import get_policy_manager
            return get_policy_manager()
        except Exception:
            return None

    def _refresh_governance_log(self) -> None:
        """重新讀取 PolicyManager 審計日誌並更新 Treeview。"""
        for item in self.governance_tree.get_children():
            self.governance_tree.delete(item)

        manager = self._get_policy_manager_safely()
        if manager is None:
            self.governance_count_label.config(text="PolicyManager 不可用", foreground="red")
            return

        try:
            records = manager.get_audit_log(limit=200)
        except Exception as exc:
            self.governance_count_label.config(
                text=f"讀取失敗: {exc}", foreground="red"
            )
            return

        if not records:
            self.governance_count_label.config(text="共 0 筆記錄", foreground="gray")
            self._show_governance_empty_state()
            return

        for record in records:
            timestamp_raw = record.get("timestamp", "")
            timestamp_display = str(timestamp_raw)[:19].replace("T", " ")
            tool_name = record.get("tool_name", "")
            action = record.get("action", "")
            score = f"{record.get('score', 0.0):.2f}"
            rule_id = record.get("rule_id", "") or "-"
            coaching_mode = record.get("coaching_mode", "")
            tag = action if action in ("allow", "deny", "approve") else ""

            self.governance_tree.insert(
                "",
                tk.END,
                values=(timestamp_display, tool_name, action, score, rule_id, coaching_mode),
                tags=(tag,),
            )

        self.governance_count_label.config(
            text=f"共 {len(records)} 筆記錄", foreground="gray"
        )

    def _show_governance_empty_state(self) -> None:
        """在詳情面板顯示空狀態提示。"""
        self.governance_detail_text.config(state=tk.NORMAL)
        self.governance_detail_text.delete("1.0", tk.END)
        self.governance_detail_text.insert(
            tk.END,
            "尚無審計記錄。\n\n啟動伺服器並執行工具呼叫後，審計日誌會出現在此處。",
        )
        self.governance_detail_text.config(state=tk.DISABLED)

    def _on_governance_selection_changed(self, event=None) -> None:
        """處理 Treeview 選擇事件，於詳情面板顯示選中條目的完整資訊。"""
        selected = self.governance_tree.selection()
        if not selected:
            return

        item_values = self.governance_tree.item(selected[0], "values")
        if not item_values or len(item_values) < 2:
            return

        timestamp_display = item_values[0]
        tool_name = item_values[1]

        manager = self._get_policy_manager_safely()
        if manager is None:
            return

        try:
            records = manager.get_audit_log(limit=200, tool_filter=tool_name)
        except Exception:
            return

        # 找到與所選行時間戳及工具名稱匹配的記錄（精確匹配前 19 字元）
        matched_record = next(
            (
                r for r in records
                if str(r.get("timestamp", ""))[:19].replace("T", " ") == timestamp_display
                and r.get("tool_name") == tool_name
            ),
            None,
        )

        self._render_governance_detail(matched_record)

    def _render_governance_detail(self, record: dict | None) -> None:
        """將審計記錄渲染到詳情面板。

        Compact 模式只顯示決策摘要（action + reason）。
        Full 模式額外顯示 standard、suggestion、example、請求參數與規則資訊。

        Args:
            record: to_record() 格式的審計字典，None 時顯示佔位提示。
        """
        self.governance_detail_text.config(state=tk.NORMAL)
        self.governance_detail_text.delete("1.0", tk.END)

        if record is None:
            self.governance_detail_text.insert(
                tk.END,
                "找不到對應的詳細記錄，可能已超出 PolicyManager 快取上限。",
            )
            self.governance_detail_text.config(state=tk.DISABLED)
            return

        is_compact = self.var_governance_compact.get()

        lines: list[str] = [
            f"審計 ID  : {record.get('id', '')}",
            f"時間     : {record.get('timestamp', '')}",
            f"工具名稱 : {record.get('tool_name', '')}",
            f"操作名稱 : {record.get('action_name', '') or '-'}",
            f"治理模式 : {record.get('coaching_mode', '')}",
            f"會話 ID  : {record.get('session_id', '') or '-'}",
            "",
            "--- 決策摘要 ---",
            f"動作     : {record.get('action', '')}",
            f"分數     : {record.get('score', 0.0):.3f}",
            f"規則 ID  : {record.get('rule_id', '') or '-'}",
            f"原因     : {record.get('reason', '') or '-'}",
        ]

        if not is_compact:
            # Full 模式：嘗試從 PolicyManager 取得完整規則說明
            manager = self._get_policy_manager_safely()
            rule_id = record.get("rule_id", "")
            full_detail: dict | None = None
            if manager and rule_id:
                try:
                    full_detail = manager.explain_rule(rule_id)
                except Exception:
                    full_detail = None

            lines += [
                "",
                "--- 完整 CoachingResponse ---",
            ]

            if full_detail:
                coaching = full_detail.get("coaching", {})
                lines += [
                    f"標準     : {coaching.get('standard', '') or '-'}",
                    f"建議     : {coaching.get('suggestion', '') or '-'}",
                    f"範例     : {coaching.get('example', '') or '-'}",
                    "",
                    "--- 規則資訊 ---",
                    f"規則描述 : {full_detail.get('description', '') or '-'}",
                    f"Pattern  : {full_detail.get('pattern', '') or '-'}",
                    f"嚴重程度 : {full_detail.get('severity', '') or '-'}",
                    f"Policy   : {full_detail.get('policy_name', '') or '-'}",
                    f"Scope    : {full_detail.get('policy_scope', '') or '-'}",
                    f"執行模式 : {full_detail.get('enforcement', '') or '-'}",
                ]
            else:
                lines.append("（此規則無詳細資訊，或規則已不存在於目前的 PolicyManager）")

            # 顯示請求參數（脫敏後已由 PolicyManager 處理）
            request_params = record.get("request_params", {})
            if request_params:
                lines += [
                    "",
                    "--- 請求參數（脫敏）---",
                    json.dumps(request_params, ensure_ascii=False, indent=2),
                ]

        self.governance_detail_text.insert(tk.END, "\n".join(lines))
        self.governance_detail_text.config(state=tk.DISABLED)

    def _clear_governance_log(self) -> None:
        """清除 PolicyManager 審計日誌並更新 UI。"""
        manager = self._get_policy_manager_safely()
        if manager is None:
            messagebox.showwarning("警告", "PolicyManager 不可用，無法清除審計日誌。")
            return

        if not messagebox.askyesno("確認清除", "確定要清除所有審計日誌嗎？此操作不可復原。"):
            return

        try:
            manager.clear_audit_log()
        except Exception as exc:
            messagebox.showerror("錯誤", f"清除失敗: {exc}")
            return

        self._refresh_governance_log()
        self._show_governance_empty_state()

    ###
    # [UI Features - About Tab]
    ###
    # 版本說明與使用指南分頁
    def _create_about_tab(self) -> None:
        """建立關於分頁（版本說明與使用指南）。"""
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="ℹ️ 關於")
        
        # === 版本資訊區 ===
        version_frame = ttk.LabelFrame(tab, text="版本資訊", padding=10)
        version_frame.pack(fill=tk.X, pady=(0, 10))
        
        version_info = """
🚀 統一代理生態系統 MCP 伺服器
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

版本：3.3.1
發布日期：2026-01-11
標準等級：L5 Laboratory Grade
工具數量：原子工具80個組成共 26 個複合工具，包含 20 個核心工具與 6 個插件工具。

作者：Reagan Fu
Email：reagan.fue@gmail.com
開發環境：Antigravity
授權：MIT License
"""
        version_text = scrolledtext.ScrolledText(
            version_frame, 
            height=10, 
            wrap=tk.WORD,
            font=("Consolas", 10)
        )
        version_text.pack(fill=tk.BOTH, expand=True)
        version_text.insert(tk.END, version_info.strip())
        version_text.config(state=tk.DISABLED)
        
        # === 使用說明區 ===
        usage_frame = ttk.LabelFrame(tab, text="快速使用指南", padding=10)
        usage_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        usage_info = """
📦 快速部署 (Plug-and-Play)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
本伺服器已支援全自動化部署：
1. 直接執行啟動器 (launcher.py 或 exe)
2. 系統將自動檢測並安裝所需依賴 (含瀏覽器)
3. 啟動完成後，即可使用

🔗 智慧連接 (Smart Connect)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. 點擊「複製 MCP 配置」按鈕
2. 貼入 Cursor/Antigravity 設定檔
   (系統已自動偵測並寫入正確的 Python/EXE 路徑)
3. 重啟客戶端即可

🛠️ 功能模組
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• 數據庫：SQL 查詢、資料表管理、TypeScript 生成
• 瀏覽器：網頁自動化、截圖、效能審計
• 基礎設施：環境配置、專案掃描
• 調試：日誌分析、錯誤診斷、效能剖析
• 品質管控：代碼風格、自動測試
• Git 整合：版本控制、變更追蹤
• 智慧迭代：任務管理、自動優化
• 記憶系統：長期知識庫
• 認知引擎：結構化推理

📖 文檔位置
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• 編碼標準：docs/CODING_STANDARD.md
• 操作指南：docs/guides/
• AI 協作：.ai/memory.md
"""
        usage_text = scrolledtext.ScrolledText(
            usage_frame, 
            height=18, 
            wrap=tk.WORD,
            font=("Consolas", 10)
        )
        usage_text.pack(fill=tk.BOTH, expand=True)
        usage_text.insert(tk.END, usage_info.strip())
        usage_text.config(state=tk.DISABLED)
        
        # === 底部連結區 ===
        link_frame = ttk.Frame(tab)
        link_frame.pack(fill=tk.X)
        
        ttk.Label(
            link_frame, 
            text="© 2026 Reagan Fu. Built with ❤️ using Antigravity.【靈感源自牛馬辛勤工作的日常】",
            font=("Arial", 9)
        ).pack(side=tk.LEFT)


def run_cli_mode() -> None:
    """命令列互動模式。"""
    print("=" * 50)
    print("  統一代理生態系統 MCP 伺服器啟動器")
    print("=" * 50)
    print()
    print("[1] 啟動伺服器 (stdio 模式)")
    print("[2] 測試配置")
    print("[3] 系統自檢")
    print("[4] 顯示 MCP 客戶端配置")
    print("[5] 退出")
    print()
    
    checker = SystemChecker()
    
    while True:
        choice = input("請選擇 [1-5]: ").strip()
        
        if choice == "1":
            print("\n正在啟動伺服器...")
            print("按 Ctrl+C 停止\n")
            try:
                subprocess.run(
                    [sys.executable, "-m", "src.server", "--stdio"],
                    cwd=str(PROJECT_ROOT)
                )
            except KeyboardInterrupt:
                print("\n伺服器已停止")
        
        elif choice == "2":
            print("\n執行配置測試...\n")
            subprocess.run(
                [sys.executable, "-m", "src.server", "--test"],
                cwd=str(PROJECT_ROOT)
            )
            print()
        
        elif choice == "3":
            print("\n執行系統自檢...\n")
            results = checker.run_all_checks()
            
            for r in results:
                print(f"  {r['status']} {r['name']}: {r['detail']}")
            
            if checker.errors:
                print(f"\n發現 {len(checker.errors)} 個錯誤：")
                for e in checker.errors:
                    print(f"  - {e.message}")
                    if e.file_path:
                        print(f"    位置: {e.file_path}:{e.line_number}")
            print()
        
        elif choice == "4":
            print(f'''
MCP 客戶端配置:

{{
  "mcpServers": {{
    "agent-runtime-mcp": {{
      "command": "python",
      "args": ["-m", "src.server", "--stdio"],
      "cwd": "{PROJECT_ROOT.as_posix()}"
    }}
  }}
}}
''')
        
        elif choice == "5":
            print("再見！")
            break
        
        else:
            print("無效選擇，請重試")


def main() -> None:
    """
    主入口函數 (Unified Entry Point)。
    
    支援模式：
    1. GUI 模式 (無參數)
    2. Stdio 伺服器模式 (--stdio) - 用於打包後的內部調用
    3. CLI 測試模式 (--cli 或 --test)
    """
    # 參數解析
    parser = argparse.ArgumentParser(description="Agent Runtime MCP Launcher")
    parser.add_argument("--stdio", action="store_true", help="Run in stdio mode (Server)")
    parser.add_argument("--cli", action="store_true", help="Run in CLI mode")
    parser.add_argument("--test", action="store_true", help="Run test mode")
    parser.add_argument("--install-browser", action="store_true", help="Install Playwright browser (Standalone)")
    parser.add_argument("--version", action="version", version=f"Agent Runtime MCP v{VERSION}")
    
    args = parser.parse_args()
    
    if args.stdio:
        # 伺服器模式 (由 GUI 或外部直接調用)
        run_server_stdio()
    elif args.install_browser:
        # 安裝瀏覽器模式 (Standalone)
        from playwright.__main__ import main as playwright_main
        sys.argv = ["playwright", "install", "chromium"]
        playwright_main()
    elif args.cli or args.test:
        # CLI 模式
        run_test_mode()
    else:
        # GUI 模式 (預設)
        try:
            root = tk.Tk()
            _app = MCPServerLauncher(root)  # noqa: F841 — mainloop keeps ref via root
            root.mainloop()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Global Crash Handler
        import traceback
        from datetime import datetime
        
        crash_file = Path("launcher_crash.log")
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        with open(crash_file, "a", encoding="utf-8") as f:
            f.write(f"\n{'='*50}\n")
            f.write(f"CRASH REPORT: {timestamp}\n")
            f.write(f"{'='*50}\n")
            traceback.print_exc(file=f)
            f.write("\n")
        
        # Try to show error dialog if GUI is available
        try:
            import tkinter.messagebox
            root = tk.Tk()
            root.withdraw()
            with open(crash_file, "r", encoding="utf-8") as f:
                log_content = f.read()[-1000:] # Last 1000 chars
            tkinter.messagebox.showerror("Launcher Crash", f"Application failed to start.\n\nSee launcher_crash.log for details.\n\nError:\n{log_content}...")
        except Exception:
            pass
        
        sys.exit(1)
