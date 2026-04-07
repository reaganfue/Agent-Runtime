"""
複合瀏覽器工具 (Composite Browser Tool) L5 Shadow Implementation
================================================================
整合瀏覽器自動化與 DOM 操作的複合工具 (Router Pattern)。
遵循 L5 實驗室級標準：使用 Controller Shadow，回傳統一 JSON。
"""

###
# [Imports]
###
import json
from typing import Any, Dict, Optional, Literal

from src.utils import get_logger
from src.tools.browser.controller import get_controller
from src.tools.browser.core import get_page_manager

logger = get_logger(__name__)

BrowserAction = Literal[
    "navigate", 
    "screenshot", 
    "click", 
    "type", 
    "press", 
    "hover", 
    "drag", 
    "upload", 
    "dom", 
    "console", 
    "network", 
    "audit",
    "pages",
    "new_page",
    "switch_page",
    "close_page",
    "clone_design"
]

# --- Helper Functions (L5 Standard) ---

def _dumps(payload: Any) -> str:
    """統一 JSON 序列化。"""
    return json.dumps(payload, indent=2, ensure_ascii=False, default=str)

def _err(message: str, code: str = "error", **details: Any) -> str:
    """統一錯誤回傳。"""
    return _dumps({
        "status": "error",
        "error": {
            "code": code,
            "message": message,
            "details": details
        }
    })

def _ok(data: Optional[Any] = None, **meta: Any) -> str:
    """統一成功回傳。"""
    payload = {"status": "success", **meta}
    if data is not None:
        payload["data"] = data
    return _dumps(payload)

# --- Handlers ---

async def _handle_navigate(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.navigate(
        url=params.get("url"),
        wait_until=params.get("wait_until", "domcontentloaded")
    )
    # If controller returned an error, propagate it at top level
    if not result.get("ok"):
        return _err(result.get("error", {}).get("message", "Navigation failed"),
                   code=result.get("error", {}).get("code", "navigate_failed"))
    return _ok(data=result)

async def _handle_screenshot(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.take_screenshot(
        full_page=params.get("full_page", False),
        selector=params.get("selector")
    )
    # The image is in result['image_base64'], we might want to separate metadata or just return all
    return _ok(data=result)

async def _handle_click(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.click(selector=params.get("selector"))
    return _ok(data=result)

async def _handle_type(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.fill_form(
        selector=params.get("selector"),
        value=params.get("value")
    )
    return _ok(data=result)

async def _handle_press(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.press_key(key=params.get("key"))
    return _ok(data=result)

async def _handle_hover(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.hover(selector=params.get("selector"))
    return _ok(data=result)

async def _handle_drag(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.drag(
        source_selector=params.get("source"),
        target_selector=params.get("target")
    )
    return _ok(data=result)

async def _handle_upload(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.upload_file(
        selector=params.get("selector"),
        file_path=params.get("file_path")
    )
    return _ok(data=result)

async def _handle_dom(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.get_dom_tree(
        selector=params.get("selector", "body"),
        max_depth=params.get("max_depth", 5)
    )
    return _ok(data=result)

async def _handle_console(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.get_console_logs()
    return _ok(data=result)

async def _handle_network(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.monitor_network()
    return _ok(data=result)

async def _handle_audit(params: Dict[str, Any]) -> str:
    ctrl = get_controller()
    result = await ctrl.performance_audit()
    return _ok(data=result)

async def _handle_item_pages(params: Dict[str, Any]) -> str:
    pm = await get_page_manager()
    # Pagemanager is still the original one, returning Dicts or Lists
    # We should wrap it here
    result = await pm.list_pages()
    return _ok(data=result)

async def _handle_new_page(params: Dict[str, Any]) -> str:
    pm = await get_page_manager()
    result = await pm.new_page(url=params.get("url"))
    return _ok(data=result)

async def _handle_switch_page(params: Dict[str, Any]) -> str:
    pm = await get_page_manager()
    result = await pm.select_page(index=params.get("index"))
    return _ok(data=result)

async def _handle_close_page(params: Dict[str, Any]) -> str:
    pm = await get_page_manager()
    result = await pm.close_page(index=params.get("index"))
    return _ok(data=result)

async def _handle_clone_design(params: Dict[str, Any]) -> str:
    url = params.get("url")
    if not url:
         return _err("URL is required for clone_design", code="missing_param")

    ctrl = get_controller()
    result = await ctrl.clone_page(url)
    
    # Same logic as atomic tool: save to file
    from src.storage import get_app_root
    from src.utils import get_timestamp_id
    
    domain = url.split("//")[-1].split("/")[0].replace(":", "_")
    filename = f"clone_{domain}_{get_timestamp_id()}.html"
    save_path = get_app_root() / "data" / "clones" / filename
    save_path.parent.mkdir(parents=True, exist_ok=True)
    
    save_path.write_text(result["html_content"], encoding="utf-8")
    
    result["file_saved"] = str(save_path)
    result["html_snippet"] = result["html_content"][:500] + "..."
    del result["html_content"]
    
    return _ok(data=result)


def register_browser_tool(mcp_server: Any) -> int:
    
    @mcp_server.tool()
    async def browser_tool(
        action: BrowserAction,
        params: Dict[str, Any] = {}
    ) -> str:
        """
        [Composite Browser Tool] 執行瀏覽器自動化與 DOM 操作。
        
        這是一個複合工具，支援多種瀏覽器操作動作 (Action)。
        
        Args:
            action (str): 操作類型，支援以下指令：
                - **navigate**: 導航至 URL
                - **screenshot**: 截圖 (全頁或選擇器)
                - **click**: 點擊元素
                - **type**: 輸入文字
                - **press**: 按下按鍵
                - **hover**: 懸停元素
                - **drag**: 拖曳元素
                - **upload**: 上傳檔案
                - **dom**: 獲取 DOM 樹結構
                - **console**: 獲取控制台日誌
                - **network**: 監控網路請求
                - **audit**: 執行效能審計
                - **pages**: 列出所有頁面
                - **new_page**: 開啟新頁面
                - **switch_page**: 切換分頁
                - **close_page**: 關閉分頁
                - **clone_design**: 複製目標網頁設計 (結構與樣式) 並存為 HTML
                
            params (dict): 各操作所需的參數字典
            
        Returns:
            str: JSON 格式的操作結果 (Unified Response)
        """
        handlers = {
            "navigate": _handle_navigate,
            "screenshot": _handle_screenshot,
            "click": _handle_click,
            "type": _handle_type,
            "press": _handle_press,
            "hover": _handle_hover,
            "drag": _handle_drag,
            "upload": _handle_upload,
            "dom": _handle_dom,
            "console": _handle_console,
            "network": _handle_network,
            "audit": _handle_audit,
            "pages": _handle_item_pages,
            "new_page": _handle_new_page,
            "switch_page": _handle_switch_page,
            "close_page": _handle_close_page,
            "clone_design": _handle_clone_design
        }
        
        handler = handlers.get(action)
        if not handler:
            return _err(f"Unknown action: {action}", code="invalid_action")
            
        try:
            return await handler(params)
            
        except ValueError as e:
             return _err(str(e), code="invalid_input")
        except RuntimeError as e:
             return _err(str(e), code="runtime_error")
        except Exception as e:
            logger.error("browser_tool_error", action=action, error=str(e))
            return _err(str(e), code="internal_error")

    return 1
