"""
Phase 4 工具層級 + workspace + hello 測試
=========================================
T4.5 — 工具精簡驗證。
"""

from __future__ import annotations

import json
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from src.tools import (
    TOOL_REGISTRY,
    ToolTier,
    get_tools_by_tier,
    get_tool_tier_summary,
)
from src.tools.composite.workspace import (
    register_workspace_tool,
    _handle_env,
    _ok,
    _err,
)


# ═══════════════════════════════════════════
# Tool Tier System
# ═══════════════════════════════════════════

class TestToolTierEnum:
    """ToolTier 枚舉測試"""

    def test_values(self):
        assert ToolTier.L0_PRIMARY.value == "L0"
        assert ToolTier.L1_COMPOSITE.value == "L1"
        assert ToolTier.L2_INTERNAL.value == "L2"


class TestToolRegistry:
    """TOOL_REGISTRY 結構測試"""

    def test_registry_format(self):
        """每個條目都是 4-tuple"""
        for entry in TOOL_REGISTRY:
            assert len(entry) == 4, f"Entry {entry[0]} should be 4-tuple"
            feature, module, func, tier = entry
            assert isinstance(feature, str)
            assert isinstance(module, str)
            assert isinstance(func, str)
            assert isinstance(tier, ToolTier)

    def test_l0_primary_count(self):
        """L0 Primary 工具數量"""
        l0 = get_tools_by_tier(ToolTier.L0_PRIMARY)
        assert len(l0) == 7, f"Expected 7 L0 tools, got {len(l0)}"
        names = [t[0] for t in l0]
        assert "agent_hub" in names
        assert "think" in names
        assert "governance" in names
        assert "runtime" in names
        assert "workspace" in names

    def test_l1_composite_count(self):
        """L1 Composite 工具至少有 10 個"""
        l1 = get_tools_by_tier(ToolTier.L1_COMPOSITE)
        assert len(l1) >= 10

    def test_tier_summary(self):
        """工具層級摘要"""
        summary = get_tool_tier_summary()
        assert "tiers" in summary
        assert "counts" in summary
        assert "total" in summary
        assert summary["counts"]["L0"] == 7
        assert summary["total"] == len(TOOL_REGISTRY)


# ═══════════════════════════════════════════
# workspace_tool
# ═══════════════════════════════════════════

class TestWorkspaceTool:
    """workspace_tool 測試"""

    def test_register(self):
        mock_server = MagicMock()
        mock_server.tool.return_value = lambda f: f
        count = register_workspace_tool(mock_server)
        assert count == 1

    @pytest.mark.asyncio
    async def test_env_action(self):
        result = json.loads(await _handle_env({}))
        assert result["status"] == "success"
        assert result["action"] == "env"
        assert "project_root" in result["data"]
        assert "python_version" in result["data"]

    def test_ok_helper(self):
        result = json.loads(_ok("test", {"key": "value"}))
        assert result["status"] == "success"
        assert result["action"] == "test"
        assert result["data"]["key"] == "value"

    def test_err_helper(self):
        result = json.loads(_err("test", "something went wrong"))
        assert result["status"] == "error"
        assert result["error"] == "something went wrong"


# ═══════════════════════════════════════════
# Hello Handshake
# ═══════════════════════════════════════════

class TestHelloHandshake:
    """hello 工具測試"""

    def test_hello_tool_structure(self):
        """驗證 hello 函式存在且可調用"""
        from src.server import _register_hello_tool
        mock_server = MagicMock()
        mock_server.tool.return_value = lambda f: f
        _register_hello_tool(mock_server)
        # 確認 tool() 被調用了
        mock_server.tool.assert_called_once()

    @pytest.mark.asyncio
    async def test_hello_profile_content(self):
        """驗證 hello 回傳的 profile 結構"""
        from src.server import _register_hello_tool

        # 捕獲註冊的 async function
        captured_func = None
        mock_server = MagicMock()
        def capture_decorator(f):
            nonlocal captured_func
            captured_func = f
            return f
        mock_server.tool.return_value = capture_decorator
        _register_hello_tool(mock_server)

        assert captured_func is not None
        result = await captured_func()
        data = json.loads(result)

        assert data["status"] == "success"
        assert data["action"] == "hello"
        profile = data["data"]
        assert profile["name"] == "Agent Runtime MCP"
        assert "version" in profile
        assert "capabilities" in profile

        caps = profile["capabilities"]
        assert caps["coaching_mode"] is True
        assert caps["hot_reload"] is True
        assert caps["trc_vm_framework"] is True
        assert caps["semantic_routing"] is True

    @pytest.mark.asyncio
    async def test_hello_includes_agents(self):
        """hello 回傳包含 Agent 清單"""
        from src.server import _register_hello_tool

        captured_func = None
        mock_server = MagicMock()
        def capture_decorator(f):
            nonlocal captured_func
            captured_func = f
            return f
        mock_server.tool.return_value = capture_decorator
        _register_hello_tool(mock_server)

        result = json.loads(await captured_func())
        profile = result["data"]
        assert "agents" in profile
        assert isinstance(profile["agents"], list)
        # 至少應有 runtime/ 目錄下定義的 Agent
        if profile["agents"]:
            assert "name" in profile["agents"][0]

    @pytest.mark.asyncio
    async def test_hello_includes_tools(self):
        """hello 回傳包含工具層級摘要"""
        from src.server import _register_hello_tool

        captured_func = None
        mock_server = MagicMock()
        def capture_decorator(f):
            nonlocal captured_func
            captured_func = f
            return f
        mock_server.tool.return_value = capture_decorator
        _register_hello_tool(mock_server)

        result = json.loads(await captured_func())
        profile = result["data"]
        assert "tools" in profile
        if profile["tools"]:
            assert "counts" in profile["tools"]
