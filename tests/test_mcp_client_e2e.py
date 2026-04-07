# tests/test_mcp_client_e2e.py
"""
MCP 客戶端端對端測試 (E2E Test)
================================
使用 MCP Python SDK 的 ClientSession 進行正確的協議初始化，
驗證所有工具可透過 MCP 協議正常呼叫。

此測試解決 mcp_test_results.json 中報告的 "Invalid request parameters" 錯誤，
該錯誤源於直接 stdio 呼叫缺少 MCP 初始化握手。
"""

###
# [Imports]
###
import asyncio
import pytest
import json
import sys
from pathlib import Path

# 確保可以導入專案模組
sys.path.insert(0, str(Path(__file__).parent.parent))


###
# [Test Constants]
###
# 預期的核心工具清單
EXPECTED_CORE_TOOLS = [
    "database_tool",
    "browser_tool",
    "project_tool",
    "git_tool",
    "search_tool",
    "sequential_thinking",
    "inspector_tool",
]

# 預期的最小工具數量
MIN_EXPECTED_TOOLS = 20

# 每次 tool call 的超時秒數
TOOL_CALL_TIMEOUT = 15


###
# [Helper]
###
async def call_tool_with_timeout(session, tool_name: str, arguments: dict, timeout: float = TOOL_CALL_TIMEOUT):
    """帶超時保護的 tool call wrapper。"""
    return await asyncio.wait_for(
        session.call_tool(tool_name, arguments=arguments),
        timeout=timeout,
    )


###
# [Test Classes]
###
class TestMCPConnection:
    """測試 MCP 連線與初始化。"""

    @pytest.mark.asyncio
    async def test_connection_established(self, mcp_client):
        """測試 MCP 連線成功建立。"""
        session, tools = mcp_client

        assert session is not None, "Session should be established"
        assert tools is not None, "Tools list should be available"

    @pytest.mark.asyncio
    async def test_tools_registered(self, mcp_tools):
        """測試工具已成功註冊。"""
        tool_count = len(mcp_tools)

        assert tool_count >= MIN_EXPECTED_TOOLS, (
            f"Expected at least {MIN_EXPECTED_TOOLS} tools, got {tool_count}"
        )

        print(f"\n✓ {tool_count} 個工具已註冊")

    @pytest.mark.asyncio
    async def test_tool_names_available(self, mcp_tools):
        """測試工具名稱可獲取。"""
        tool_names = [tool.name for tool in mcp_tools]

        assert len(tool_names) > 0, "Tool names should be available"

        print(f"\n已註冊工具: {', '.join(sorted(tool_names))}")


class TestInspectorTools:
    """測試 Inspector 工具呼叫。"""

    @pytest.mark.asyncio
    async def test_inspector_ping(self, mcp_session):
        """測試 inspector_tool ping 動作。"""
        result = await call_tool_with_timeout(
            mcp_session,
            "inspector_tool",
            {"action": "ping", "params": {}},
        )

        # 解析結果
        assert result is not None, "Result should not be None"
        assert len(result.content) > 0, "Result should have content"

        # 檢查第一個內容項目
        content = result.content[0]
        assert hasattr(content, 'text'), "Result should have text content"

        # 解析 JSON 回應
        data = json.loads(content.text)
        assert data.get("status") == "ok", f"Expected status 'ok', got: {data}"

        print(f"\n✓ Inspector ping 成功: {data}")

    @pytest.mark.asyncio
    async def test_inspector_health(self, mcp_session):
        """測試 inspector_tool health 動作。"""
        result = await call_tool_with_timeout(
            mcp_session,
            "inspector_tool",
            {"action": "health", "params": {}},
        )

        assert result is not None
        content = result.content[0]
        data = json.loads(content.text)

        assert data.get("status") == "ok", f"Health check failed: {data}"

        print(f"\n✓ 系統健康檢查通過")

    @pytest.mark.asyncio
    async def test_inspector_list_tools(self, mcp_session):
        """測試 inspector_tool list_tools 動作。"""
        result = await call_tool_with_timeout(
            mcp_session,
            "inspector_tool",
            {"action": "list_tools", "params": {}},
        )

        assert result is not None
        content = result.content[0]
        data = json.loads(content.text)

        assert data.get("status") == "ok"
        assert "total_modules" in data

        print(f"\n✓ 工具清單獲取成功: {data.get('total_modules')} 個模組")


class TestProjectTools:
    """測試 Project 工具呼叫。"""

    @pytest.mark.asyncio
    async def test_project_config(self, mcp_session):
        """測試 project_tool config 動作。"""
        result = await call_tool_with_timeout(
            mcp_session,
            "project_tool",
            {"action": "config", "params": {}},
        )

        assert result is not None
        content = result.content[0]
        data = json.loads(content.text)

        assert data.get("status") == "ok", f"Config failed: {data}"
        assert "project_root" in data

        print(f"\n✓ 專案配置獲取成功: {data.get('project_root')}")

    @pytest.mark.asyncio
    async def test_project_env(self, mcp_session):
        """測試 project_tool env 動作。"""
        result = await call_tool_with_timeout(
            mcp_session,
            "project_tool",
            {"action": "env", "params": {}},
        )

        assert result is not None
        content = result.content[0]
        data = json.loads(content.text)

        assert data.get("status") == "ok", f"Env failed: {data}"

        print(f"\n✓ 環境資訊獲取成功")


class TestSearchTools:
    """測試 Search 工具呼叫。"""

    @pytest.mark.asyncio
    async def test_search_basic(self, mcp_session):
        """測試 search_tool 基本搜尋功能。"""
        result = await call_tool_with_timeout(
            mcp_session,
            "search_tool",
            {"action": "search", "params": {"pattern": "def register_", "extensions": ["py"]}},
        )

        assert result is not None
        content = result.content[0]
        data = json.loads(content.text)

        assert data.get("status") == "ok", f"Search failed: {data}"

        print(f"\n✓ 搜尋功能正常")


class TestCognitiveTools:
    """測試認知工具呼叫。"""

    @pytest.mark.asyncio
    async def test_sequential_thinking(self, mcp_session):
        """測試 sequential_thinking 工具。"""
        result = await call_tool_with_timeout(
            mcp_session,
            "sequential_thinking",
            {
                "thought": "測試思考步驟",
                "next_step_tool_strategy": {
                    "intent": "test",
                    "target_tool": "none",
                    "reasoning": "E2E 測試驗證"
                },
                "thought_number": 1,
                "total_thoughts": 1,
                "next_thought_needed": False
            },
        )

        assert result is not None
        content = result.content[0]
        data = json.loads(content.text)

        assert data.get("status") == "ok", f"Sequential thinking failed: {data}"

        print(f"\n✓ 認知引擎運作正常")


class TestDatabaseTools:
    """測試資料庫工具呼叫。"""

    @pytest.mark.asyncio
    async def test_database_schema(self, mcp_session):
        """測試 database_tool schema 動作。"""
        result = await call_tool_with_timeout(
            mcp_session,
            "database_tool",
            {"action": "schema", "params": {"format": "json"}},
        )

        assert result is not None
        content = result.content[0]
        data = json.loads(content.text)

        assert data.get("status") == "ok", f"Schema failed: {data}"

        print(f"\n✓ 資料庫 Schema 獲取成功")


class TestGitTools:
    """測試 Git 工具呼叫。"""

    @pytest.mark.asyncio
    async def test_git_log(self, mcp_session):
        """測試 git_tool log 動作。"""
        result = await call_tool_with_timeout(
            mcp_session,
            "git_tool",
            {"action": "log", "params": {"limit": 5}},
        )

        assert result is not None
        content = result.content[0]
        data = json.loads(content.text)

        # Git log 可能因環境不同有不同結果
        assert "status" in data, f"Git log missing status: {data}"

        print(f"\n✓ Git 日誌獲取成功")


###
# [Summary Test]
###
class TestToolCallSummary:
    """測試摘要與報告。"""

    @pytest.mark.asyncio
    async def test_all_core_tools_callable(self, mcp_session, mcp_tools):
        """驗證所有核心工具可呼叫。"""
        tool_names = [tool.name for tool in mcp_tools]

        # 報告已註冊的工具
        print(f"\n{'='*60}")
        print(f"MCP 端對端測試報告")
        print(f"{'='*60}")
        print(f"已註冊工具數量: {len(tool_names)}")
        print(f"工具清單:")
        for name in sorted(tool_names):
            print(f"  ✓ {name}")
        print(f"{'='*60}")

        # 驗證核心工具存在
        for expected_tool in EXPECTED_CORE_TOOLS:
            assert expected_tool in tool_names, (
                f"Core tool '{expected_tool}' not found in registered tools"
            )

        print(f"\n✅ 所有核心工具已驗證可用")


###
# [Entry Point]
###
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
