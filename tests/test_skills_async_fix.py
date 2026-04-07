"""
技能工具修復驗證測試
====================
驗證技能工具的 async/await 修復是否正確。

測試項目:
1. 驗證所有實作函數為 async 函數
2. 驗證函數可正常呼叫且返回正確格式
3. 驗證 skills_policy.json 存在且格式正確

修復背景:
- middleware/core.py 的 protect 裝飾器使用 await
- 同步函數導致 TypeError: object str can't be used in 'await' expression
- 解決方案: 將所有實作函數改為 async
"""

import pytest
import asyncio
from unittest.mock import MagicMock, patch
from typing import Any


class TestSkillsAsyncFix:
    """技能工具 async 修復測試類別。"""

    def test_list_skills_impl_is_async(self):
        """驗證 list_skills_impl 為異步函數。"""
        from src.tools.skills_shadow import list_skills_impl
        import inspect

        assert inspect.iscoroutinefunction(list_skills_impl), "list_skills_impl 必須是 async 函數"

    def test_load_skill_impl_is_async(self):
        """驗證 load_skill_impl 為異步函數。"""
        from src.tools.skills_shadow import load_skill_impl
        import inspect

        assert inspect.iscoroutinefunction(load_skill_impl), "load_skill_impl 必須是 async 函數"

    def test_verify_skill_used_impl_is_async(self):
        """驗證 verify_skill_used_impl 為異步函數。"""
        from src.tools.skills_shadow import verify_skill_used_impl
        import inspect

        assert inspect.iscoroutinefunction(verify_skill_used_impl), (
            "verify_skill_used_impl 必須是 async 函數"
        )

    def test_get_policy_impl_is_async(self):
        """驗證 get_policy_impl 為異步函數。"""
        from src.tools.skills_shadow import get_policy_impl
        import inspect

        assert inspect.iscoroutinefunction(get_policy_impl), "get_policy_impl 必須是 async 函數"

    @pytest.mark.asyncio
    async def test_list_skills_impl_returns_valid_response(self):
        """驗證 list_skills_impl 返回有效響應。"""
        from src.tools.skills_shadow import list_skills_impl

        with patch("src.tools.skills_shadow.loader") as mock_loader:
            mock_loader.list_skills.return_value = []

            result = await list_skills_impl()

            assert isinstance(result, str), "返回類型必須為字串"
            assert "ok" in result.lower() or "true" in result.lower(), "返回內容應包含狀態資訊"

    @pytest.mark.asyncio
    async def test_get_policy_impl_returns_valid_response(self):
        """驗證 get_policy_impl 返回有效響應。"""
        from src.tools.skills_shadow import get_policy_impl

        with patch("src.tools.skills_shadow.policy_manager") as mock_policy:
            mock_policy.get_policy.return_value = MagicMock(version="1.0", rules=[])

            result = await get_policy_impl()

            assert isinstance(result, str), "返回類型必須為字串"

    def test_register_skills_tool_returns_correct_count(self):
        """驗證 register_skills_tool 註冊 4 個工具。"""
        from src.tools.skills_shadow import register_skills_tool

        mock_mcp = MagicMock()
        mock_mcp.tool = MagicMock()

        count = register_skills_tool(mock_mcp)

        assert count == 4, "應註冊 4 個技能工具"
        assert mock_mcp.tool.call_count == 4, "MCP.tool 應被調用 4 次"


class TestSkillsPolicyFile:
    """技能策略檔案測試類別。"""

    def test_skills_policy_json_exists(self):
        """驗證 skills_policy.json 檔案存在。"""
        from pathlib import Path
        import os

        project_root = Path(__file__).parent.parent
        policy_file = project_root / "data" / "skills_policy.json"

        assert policy_file.exists(), f"skills_policy.json 不存在於 {policy_file}"

    def test_skills_policy_json_is_valid_json(self):
        """驗證 skills_policy.json 為有效 JSON。"""
        import json
        from pathlib import Path

        project_root = Path(__file__).parent.parent
        policy_file = project_root / "data" / "skills_policy.json"

        if policy_file.exists():
            with open(policy_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            assert isinstance(data, dict), "JSON 必須為物件格式"
            assert "version" in data or "enabled_skills" in data, (
                "JSON 應包含 version 或 enabled_skills 欄位"
            )


class TestSkillsShadowModule:
    """影子模組整合測試。"""

    def test_all_impl_functions_are_async(self):
        """驗證所有實作函數皆為 async。"""
        from src.tools.skills_shadow import (
            list_skills_impl,
            load_skill_impl,
            verify_skill_used_impl,
            get_policy_impl,
        )
        import inspect

        functions = [list_skills_impl, load_skill_impl, verify_skill_used_impl, get_policy_impl]

        for func in functions:
            assert inspect.iscoroutinefunction(func), f"{func.__name__} 必須是 async 函數"

    def test_functions_have_proper_signatures(self):
        """驗證函數簽章符合預期。"""
        from src.tools.skills_shadow import (
            list_skills_impl,
            load_skill_impl,
            verify_skill_used_impl,
            get_policy_impl,
        )
        import inspect

        sig = inspect.signature(list_skills_impl)
        assert "str" in str(sig), "應有返回類型 str"

        sig = inspect.signature(load_skill_impl)
        params = sig.parameters
        assert "skill_name" in params, "應有 skill_name 參數"
        assert "mode" in params, "應有 mode 參數"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
