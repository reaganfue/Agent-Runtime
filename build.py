###
# [Imports]
###
import os
import sys
import subprocess
import shutil
from pathlib import Path
import pkgutil
import importlib

# 專案根目錄

###
# [Module Constants]
###
PROJECT_ROOT = Path(__file__).parent.absolute()
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_DIR = PROJECT_ROOT / "build"
WORK_DIR = PROJECT_ROOT

def get_hidden_imports():
    """動態獲取所有需要隱藏導入的模組。"""
    hidden_imports = [
        # src 模組
        "src.server",
        "src.config",
        "src.security",
        "src.connection",
        "src.utils",
        "src.storage",
        "src.middleware",
        "src.bootstrap",
        "src.connector",
        "src.runtime",
        "src.runtime.parser",
        "src.runtime.models",
        "src.runtime.watcher",
        "src.agents",
        "src.agents.router",
        "src.agents.cognitive",
        "src.agents.executor",
        "src.agents.models",
        "src.ui.runtime_editor",
        # mcp 完整套件
        "mcp",
        "mcp.server",
        "mcp.server.fastmcp",
        "mcp.server.stdio",
        "mcp.types",
        "mcp.shared",
        # 第三方依賴
        "pydantic",
        "pydantic_core",
        "structlog",
        "pystray",
        "PIL",
        "PIL.Image",
        "playwright",
        "aiosqlite",
        "anyio",
        "httpx",
        "httpx_sse",
        "starlette",
        "uvicorn",
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan.on",
        "pydantic_settings",
        "jsonschema",
        "typing_extensions",
        "typing_inspection",
    ]
    
    # 自動掃描 src.tools 下的所有模組
    tools_dir = PROJECT_ROOT / "src" / "tools"
    if tools_dir.exists():
        print(f"正在掃描工具模組: {tools_dir}")
        for _, name, _ in pkgutil.iter_modules([str(tools_dir)]):
            module_name = f"src.tools.{name}"
            hidden_imports.append(module_name)
            print(f"  + 發現工具: {module_name}")
            
    return hidden_imports

def install_pyinstaller():
    """確保 PyInstaller 已安裝。"""
    try:
        import PyInstaller
        print("PyInstaller 已安裝。")
    except ImportError:
        print("正在安裝 PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

def build(auto_install=False, install_choice="2"):
    """執行打包流程。"""
    print("=" * 50)
    print("  Agent Runtime MCP - 自動打包程序")
    print("=" * 50)
    
    install_pyinstaller()
    
    # 清理舊的構建目錄
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR, ignore_errors=True)
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR, ignore_errors=True)
        
    hidden_imports = get_hidden_imports()
    
    # 構建 PyInstaller 指令
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--onefile",
        "--windowed",  # 使用 GUI 模式
        "--name", "Unified-MCP-Server",
        "--icon", "NONE",
        "--clean",
        # 指定 hook 目錄
        "--additional-hooks-dir", ".",
        # 完整收集這些套件（包括子模組和資料檔案）
        "--collect-all", "pydantic",
        "--collect-all", "pydantic_core",
        "--collect-all", "aiosqlite",
        "--collect-all", "anyio",
        "--collect-all", "httpx",
        "--collect-all", "httpx_sse",
        "--collect-all", "starlette",
        "--collect-all", "jsonschema",
        # 使用原生 copy-metadata 來處理 mcp 的版本資訊依賴
        "--copy-metadata", "mcp"
    ]
    
    # 添加隱藏導入
    for imp in hidden_imports:
        cmd.extend(["--hidden-import", imp])
        
    # 添加本地目錄（包含 mcp 和所有依賴套件）
    local_packages = [
        "mcp",
        "httpx_sse", "pydantic_settings", "dotenv", "sse_starlette",
        "anyio", "httpx", "jsonschema", "structlog", "aiosqlite",
        "starlette", "typing_inspection", "uvicorn", "certifi", "idna",
        "h11", "annotated_types", "click", "colorama",
    ]
    for pkg in local_packages:
        pkg_dir = PROJECT_ROOT / pkg
        if pkg_dir.exists():
            cmd.extend(["--add-data", f"{pkg};{pkg}"])
    
    cmd.extend(["--add-data", "src;src"])
    cmd.extend(["--add-data", "data;data"])

    # Phase 6: 內嵌 runtime/ 目錄（Agent 定義、Policy、Workflow）
    runtime_dir = PROJECT_ROOT / "runtime"
    if runtime_dir.exists():
        cmd.extend(["--add-data", "runtime;runtime"])
        print(f"  + 內嵌 runtime/ 目錄（Agent 定義）")

    # 指定入口腳本
    cmd.append("launcher.py")
    
    print("\n執行指令:")
    print(" ".join(cmd))
    print("\n開始打包 (這可能需要幾分鐘)...")
    
    try:
        subprocess.check_call(cmd, cwd=str(PROJECT_ROOT))
        print("\n\n" + "=" * 50)
        print("✅ 打包成功！")
        print(f"執行檔位於: {DIST_DIR / 'Unified-MCP-Server.exe'}")
        print("=" * 50)
        
        # 創建 browsers 資料夾的說明文件
        browser_dir = DIST_DIR / "browsers"
        browser_dir.mkdir(exist_ok=True)
        with open(browser_dir / "README.txt", "w", encoding="utf-8") as f:
            f.write("此目錄用於存放 Portable 瀏覽器核心。\n程式首次執行時會自動下載至此。")
        
        # 創建 data 資料夾
        data_dir = DIST_DIR / "data" / "migrations"
        data_dir.mkdir(parents=True, exist_ok=True)
        
        # 複製遷移檔案
        src_migrations = PROJECT_ROOT / "data" / "migrations"
        if src_migrations.exists():
            for f in src_migrations.glob("*.sql"):
                shutil.copy(f, data_dir / f.name)
            print(f"✅ 已複製 {len(list(data_dir.glob('*.sql')))} 個遷移檔案")
        
        # 詢問是否安裝到指定目錄並創建捷徑
        if not auto_install:
            print("\n" + "=" * 50)
            print("  安裝選項")
            print("=" * 50)
            install = input("是否安裝到 Program Files 並創建桌面捷徑？[y/N]: ").strip().lower()
            if install == 'y':
                install_program(interactive=True)
        else:
            print("\n自動安裝模式啟動...")
            install_program(interactive=False, predefined_choice=install_choice)
            
    except subprocess.CalledProcessError as e:
        print("\n\n" + "=" * 50)
        print("❌ 打包失敗")
        print(f"錯誤代碼: {e.returncode}")
        print("=" * 50)
        sys.exit(1)

def install_program(interactive=True, predefined_choice="2"):
    """安裝程式到指定目錄並創建桌面捷徑。"""
    
    if interactive:
        print("\n選擇安裝位置:")
        print("  1. Program Files (需要管理員權限)")
        print("  2. 使用者目錄 (不需要管理員權限)")
        print("  3. 自訂目錄")
        choice = input("請選擇 [1/2/3]: ").strip()
    else:
        choice = predefined_choice
    
    if choice == "1":
        install_dir = Path(os.environ.get("PROGRAMFILES", "C:\\Program Files")) / "Unified-MCP-Server"
    elif choice == "2":
        install_dir = Path(os.environ["LOCALAPPDATA"]) / "Unified-MCP-Server"
    elif choice == "3":
        if interactive:
            custom_path = input("輸入安裝路徑: ").strip()
        else:
            print("❌ 非交互模式下不支援自訂目錄。取消安裝。")
            return
        install_dir = Path(custom_path)
    else:
        print("取消安裝")
        return
    
    print(f"\n安裝目錄: {install_dir}")
    
    try:
        # 創建安裝目錄
        install_dir.mkdir(parents=True, exist_ok=True)
        
        # 複製檔案
        exe_src = DIST_DIR / "Unified-MCP-Server.exe"
        exe_dst = install_dir / "Unified-MCP-Server.exe"
        shutil.copy(exe_src, exe_dst)
        
        # 複製 data 和 browsers 目錄
        for subdir in ["data", "browsers"]:
            src_dir = DIST_DIR / subdir
            dst_dir = install_dir / subdir
            if src_dir.exists():
                if dst_dir.exists():
                    shutil.rmtree(dst_dir)
                shutil.copytree(src_dir, dst_dir)
        
        print(f"✅ 已複製檔案到 {install_dir}")
        
        # 創建桌面捷徑
        desktop = Path(os.environ["USERPROFILE"]) / "Desktop"
        create_shortcut(
            exe_dst,
            desktop / "Agent Runtime MCP.lnk",
            "統一代理生態系統 MCP 伺服器"
        )
        print(f"✅ 已創建桌面捷徑")
        
        print("\n" + "=" * 50)
        print("  🎉 安裝完成！")
        print(f"  安裝位置: {install_dir}")
        print(f"  桌面捷徑: Agent Runtime MCP")
        print("=" * 50)
        
    except PermissionError:
        print("❌ 權限不足，請以系統管理員身份執行")
    except Exception as e:
        print(f"❌ 安裝失敗: {e}")

def create_shortcut(target: Path, shortcut_path: Path, description: str):
    """使用 PowerShell 創建捷徑。"""
    ps_script = f'''
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut("{shortcut_path}")
$Shortcut.TargetPath = "{target}"
$Shortcut.WorkingDirectory = "{target.parent}"
$Shortcut.Description = "{description}"
$Shortcut.Save()
'''
    subprocess.run(["powershell", "-Command", ps_script], check=True)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Build and install MCP Server")
    parser.add_argument("--no-interactive", action="store_true", help="Run in non-interactive mode")
    parser.add_argument("--install", action="store_true", help="Auto-install after build")
    parser.add_argument("--install-choice", type=str, default="2", help="Install location choice (1=ProgFiles, 2=LocalAppData)")
    args = parser.parse_args()
    
    build(auto_install=(args.no_interactive or args.install), install_choice=args.install_choice)
