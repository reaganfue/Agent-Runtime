"""
Sample Plugin — 完整範例外掛
============================
展示 Plugin System 的所有核心能力：
  - register() 入口函式（唯一必要介面）
  - 多個工具的定義與文件
  - 工具分類（utility / data-processing）
  - 錯誤處理與防禦性輸入驗證
  - 模組層級配置（替代執行期配置注入）

外掛契約
--------
載入器（PluginLoader）只要求一件事：
  def register(mcp: FastMCP) -> None

在此函式內透過 @mcp.tool() 裝飾器宣告的每個函式都會自動
成為 MCP 工具，並記錄到 PluginLoader.plugin_tool_map 供
Policy Engine 沙箱追蹤。
"""

###
# [Plugin Configuration]
# 模組層級常數作為外掛的靜態配置。
# 若需要動態配置，可改為從環境變數讀取（os.getenv）。
###
PLUGIN_NAME = "sample_plugin"
PLUGIN_VERSION = "2.0.0"
DEFAULT_GREETING_LANGUAGE = "zh-tw"   # 可選值: "zh-tw" | "en"
MAX_REPEAT_COUNT = 10                  # 安全上限，防止輸出爆炸


###
# [Imports]
###
from typing import Any


###
# [Tool Implementations]
###

def _greet(name: str, language: str) -> str:
    """根據語言產生問候語。純函式，便於獨立測試。"""
    name = name.strip()
    if not name:
        raise ValueError("name 不可為空白字串")

    greetings = {
        "zh-tw": f"你好，{name}！來自 {PLUGIN_NAME} 的問候。",
        "en": f"Hello, {name}! Greetings from {PLUGIN_NAME}.",
    }
    return greetings.get(language, greetings["en"])


def _repeat_text(text: str, count: int) -> str:
    """將文字重複指定次數，以換行分隔。純函式，便於獨立測試。"""
    text = text.strip()
    if not text:
        raise ValueError("text 不可為空白字串")
    if not 1 <= count <= MAX_REPEAT_COUNT:
        raise ValueError(f"count 必須介於 1 到 {MAX_REPEAT_COUNT} 之間，收到：{count}")
    return "\n".join([text] * count)


def _summarize_numbers(numbers_str: str) -> dict:
    """解析逗號分隔的數字字串並回傳統計摘要。"""
    raw_parts = [part.strip() for part in numbers_str.split(",") if part.strip()]
    if not raw_parts:
        raise ValueError("numbers 不可為空，請傳入以逗號分隔的數字，例如：1, 2, 3")

    parsed = []
    for part in raw_parts:
        try:
            parsed.append(float(part))
        except ValueError:
            raise ValueError(f"無法將 '{part}' 解析為數字")

    total = sum(parsed)
    count = len(parsed)
    return {
        "count": count,
        "sum": total,
        "average": round(total / count, 4),
        "min": min(parsed),
        "max": max(parsed),
    }


###
# [Plugin Entry Point]
###

def register(mcp: Any) -> None:
    """
    外掛入口函式 — PluginLoader 呼叫此函式以完成工具註冊。

    所有透過 @mcp.tool() 宣告的函式都會被加入工具清單，
    並由 PluginLoader 記錄所有權到 plugin_tool_map。

    Parameters
    ----------
    mcp:
        FastMCP 實例，由 PluginLoader 傳入，外掛不應自行建立。
    """

    @mcp.tool()
    def sample_greet(name: str, language: str = DEFAULT_GREETING_LANGUAGE) -> str:
        """
        [Sample Plugin] 多語問候工具。

        根據指定語言向使用者問候，展示帶有預設參數的工具定義。

        Args:
            name:     被問候者的名稱（不可為空白）。
            language: 問候語言，支援 "zh-tw"（繁體中文）或 "en"（英文）。
                      預設值由外掛配置 DEFAULT_GREETING_LANGUAGE 決定。

        Returns:
            問候字串。

        Raises:
            ValueError: 若 name 為空白或 language 不在支援清單中（降級為英文）。
        """
        try:
            return _greet(name, language)
        except ValueError as exc:
            return f"[{PLUGIN_NAME}] 輸入錯誤：{exc}"

    @mcp.tool()
    def sample_repeat(text: str, count: int = 3) -> str:
        """
        [Sample Plugin] 文字重複工具。

        將輸入文字重複指定次數並以換行分隔後回傳，
        展示帶有數值範圍驗證的工具定義。

        Args:
            text:  要重複的文字（不可為空白）。
            count: 重複次數，必須介於 1 到 10 之間。預設為 3。

        Returns:
            重複後的多行字串。
        """
        try:
            return _repeat_text(text, count)
        except ValueError as exc:
            return f"[{PLUGIN_NAME}] 輸入錯誤：{exc}"

    @mcp.tool()
    def sample_stats(numbers: str) -> str:
        """
        [Sample Plugin] 數字統計工具。

        解析逗號分隔的數字清單並回傳統計摘要（總數、平均值、最小值、最大值），
        展示有資料處理邏輯的工具定義。

        Args:
            numbers: 以逗號分隔的數字字串，例如：``"1, 2.5, 3, 4"``。

        Returns:
            JSON 格式的統計結果字串，包含 count、sum、average、min、max。
        """
        import json
        try:
            result = _summarize_numbers(numbers)
            return json.dumps(result, ensure_ascii=False)
        except ValueError as exc:
            return f"[{PLUGIN_NAME}] 輸入錯誤：{exc}"
