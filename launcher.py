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
from dataclasses import dataclass, field, asdict

###
# [Constants & Config]
###
# 路徑配置
PROJECT_ROOT = Path(__file__).parent
ERROR_REPORTS_DIR = PROJECT_ROOT / "logs" / "error_reports"


###
# [Helper Classes]
###
# 輔助資料結構與工具類
@dataclass
class ErrorReport:
    """
    錯誤報告資料結構。
    
    Attributes:
        timestamp: 發生時間
        category: 錯誤分類
        message: 錯誤訊息
        file_path: 檔案路徑
        line_number: 行號
        traceback: 完整堆疊追蹤
        suggestion: 修復建議
    """
    timestamp: str
    category: str
    message: str
    file_path: str | None = None
    line_number: int | None = None
    traceback: str | None = None
    suggestion: str | None = None
    
    def to_dict(self) -> dict[str, Any]:
        """轉換為字典。"""
        return asdict(self)
    
    def to_display(self) -> str:
        """格式化為顯示文字。"""
        lines = [
            f"[{self.timestamp}] {self.category}",
            f"  訊息: {self.message}",
        ]
        if self.file_path:
            lines.append(f"  位置: {self.file_path}:{self.line_number}")
        if self.suggestion:
            lines.append(f"  建議: {self.suggestion}")
        return "\n".join(lines)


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
            importlib.import_module(module_path)
            return {
                "name": display_name,
                "status": "✓ 通過",
                "detail": "模組載入成功",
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
        
        # 載入歷史記錄
        self._refresh_connections()
    
    def _refresh_connections(self) -> None:
        """重新整理連線記錄。"""
        # 清除舊資料
        for item in self.conn_tree.get_children():
            self.conn_tree.delete(item)
        
        # 載入連線記錄
        conn_log_file = PROJECT_ROOT / "logs" / "connections" / "connections.jsonl"
        
        if not conn_log_file.exists():
            self.conn_tree.insert("", tk.END, values=("--", "尚無連線記錄", "--", "--", "--", "--"))
            return
        
        try:
            with open(conn_log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            # 使用字典去重，保留每個 Connection ID 的最新狀態
            connections_map = {}
            for line in lines:
                try:
                    conn = json.loads(line.strip())
                    conn_id = conn.get("connection_id")
                    if conn_id:
                        connections_map[conn_id] = conn
                except json.JSONDecodeError:
                    pass
            
            # 檢查 PID 存活狀態 (Windows)
            import ctypes
            def is_pid_running(pid):
                if not pid: return False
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

            #轉換為列表並反序 (最新的在最前)
            unique_conns = list(connections_map.values())
            unique_conns.reverse() 
            
            active_count = 0
            
            for conn in unique_conns[:50]:  # 只顯示最近 50 個唯一連線
                pid = conn.get("pid", 0)
                is_alive = is_pid_running(pid) if pid else False
                
                # 如果 Log 說活躍，但 PID 已死，則視為斷開
                if conn.get("is_active", False) and not is_alive:
                    status = "🔴 已斷開 (異常用戶端退出)"
                elif is_alive:
                    status = "🟢 活躍"
                    active_count += 1
                else:
                    status = "🔴 已斷開"
                
                # 格式化時間
                conn_time = conn.get("connected_at", "")[:19].replace("T", " ")
                
                self.conn_tree.insert("", tk.END, values=(
                    conn.get("connection_id", "N/A"),
                    conn.get("client_name", "Unknown"),
                    conn.get("local_ip", "N/A"),
                    conn_time,
                    conn.get("request_count", 0),
                    status,
                ))
            
            # 更新全域狀態標籤
            # 優先級 1: GUI 啟動的子進程
            if self._process and self._process.poll() is None:
                self.conn_status_label.config(text="狀態: 🟢 伺服器運行中 (本地)", foreground="green")
            # 優先級 2: 檢測到活躍的外部連線 (如 Cursor)
            elif active_count > 0:
                self.conn_status_label.config(text=f"狀態: 🟢 伺服器運行中 (外部 x{active_count})", foreground="green")
            else:
                self.conn_status_label.config(text="狀態: ⚫ 伺服器未啟動", foreground="gray")
                
        except Exception as e:
            self.conn_tree.insert("", tk.END, values=("--", f"載入失敗: {e}", "--", "--", "--", "--"))
    
        # 載入請求日誌 (若分頁存在)
        if hasattr(self, 'req_tree'):
            self._refresh_request_logs()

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
            
            self.tray_icon = pystray.Icon("mcp_server", image, "Unified MCP Server", menu)
            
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
                    except: pass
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
        """重新整理請求日誌。"""
        for item in self.req_tree.get_children():
            self.req_tree.delete(item)
            
        req_log_file = PROJECT_ROOT / "logs" / "requests" / "requests.jsonl"
        if not req_log_file.exists():
            return

        try:
            with open(req_log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            for line in reversed(lines[-100:]): # 顯示最近 100 筆
                try:
                    req = json.loads(line.strip())
                    status_icon = "🟢" if req.get("status") == "success" else "🔴"
                    time_str = req.get("timestamp", "")[11:19] # 只取時間部分 HH:MM:SS
                    
                    item_id = self.req_tree.insert("", tk.END, values=(
                        time_str,
                        req.get("tool_name", "Unknown"),
                        f"{req.get('duration_ms', 0)} ms",
                        status_icon
                    ))
                    # 儲存完整資料供點擊查看
                    self.req_tree.item(item_id, tags=(json.dumps(req),))
                except:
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
        """刷新崩潰報告列表。"""
        for item in self.crash_tree.get_children():
            self.crash_tree.delete(item)
            
        crash_dir = PROJECT_ROOT / "logs" / "crashes"
        if not crash_dir.exists():
            return
            
        # 讀取 JSON 檔案
        reports = []
        for f in crash_dir.glob("*.json"):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                    reports.append((f, data))
            except: pass
            
        # 按時間排序 (新到舊)
        reports.sort(key=lambda x: x[1].get("timestamp", ""), reverse=True)
        
        for f, data in reports:
            ts = data.get("timestamp", "")
            exc = data.get("exception", {})
            self.crash_tree.insert(
                "", 
                tk.END, 
                values=(
                    ts.replace("T", " ")[:19],
                    exc.get("type", "Unknown"),
                    exc.get("message", "")
                ),
                tags=(str(f),) # 儲存檔案路徑
            )

    def _on_crash_double_click(self, event):
        """顯示崩潰詳情。"""
        item_id = self.crash_tree.selection()
        if not item_id: return
        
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

    def _on_request_click(self, event):
        """處理請求日誌點擊事件。"""
        item_id = self.req_tree.selection()
        if not item_id: return
        
        item = self.req_tree.item(item_id)
        if not item['tags']: return
        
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
        """執行系統自檢。"""
        self.diag_status.config(text="檢查中...", foreground="blue")
        self.root.update()
        
        # 清除舊結果
        for item in self.diag_tree.get_children():
            self.diag_tree.delete(item)
        
        # 執行檢查
        results = self.checker.run_all_checks()
        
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
                self.error_text.insert(tk.END, f"\n完整堆疊追蹤:\n")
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
            self._process = subprocess.Popen(
                [sys.executable, "-m", "src.server", "--stdio"],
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
            self._log("等待 MCP 客戶端連接...")
            
        except Exception as e:
            self._log(f"啟動失敗: {e}")
            messagebox.showerror("錯誤", f"無法啟動伺服器:\n{e}")
    
    def _stop_server(self) -> None:
        """停止伺服器。"""
        if not self._running or not self._process:
            return
        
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
    
    def _read_logs(self) -> None:
        """讀取伺服器輸出。"""
        if not self._process or not self._process.stdout:
            return
        
        try:
            for line in self._process.stdout:
                if not self._running:
                    break
                self.root.after(0, lambda l=line: self._log(l.strip()))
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
        """複製 MCP 客戶端配置。"""
        config = f'''{{"mcpServers": {{"unified-mcp": {{"command": "python", "args": ["-m", "src.server", "--stdio"], "cwd": "{PROJECT_ROOT.as_posix()}"}}}}}}'''
        self.root.clipboard_clear()
        self.root.clipboard_append(config)
        self._log("MCP 配置已複製到剪貼簿")
        messagebox.showinfo("成功", "配置已複製！")
    
    def _on_closing(self) -> None:
        """處理視窗關閉事件。"""
        if self._running:
            if messagebox.askokcancel("確認", "伺服器正在運行，確定要關閉嗎？"):
                self._stop_server()
                self.root.destroy()
        else:
            self.root.destroy()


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
    "unified-mcp": {{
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
    """主入口。"""
    parser = argparse.ArgumentParser(description="MCP 伺服器啟動器")
    parser.add_argument("--cli", action="store_true", help="使用命令列模式")
    args = parser.parse_args()
    
    if args.cli:
        run_cli_mode()
    else:
        root = tk.Tk()
        app = MCPServerLauncher(root)
        root.mainloop()


if __name__ == "__main__":
    main()
