"""
Sequential Thinking Composite Tool (L5 Shadow)
==============================================
介面層：負責參數校驗、調用 Controller、格式化 JSON 輸出。
"""

###
# [Imports]
###
import json
from typing import Any, Dict, Optional

from src.utils import get_logger
from src.tools.sequential_thinking.controller import SequentialThinkingController

logger = get_logger(__name__)

# --- Helper Functions (L5 Standard) ---

def _dumps(payload: Any) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False, default=str)

def _err(message: str, **extra: Any) -> str:
    return _dumps({"status": "error", "error": message, **extra})

def _ok(data: Optional[Any] = None, **meta: Any) -> str:
    payload = {"status": "success", **meta}
    if data is not None:
        payload["data"] = data
    return _dumps(payload)

# --- Tool Registration ---

def register_sequential_thinking_tool(mcp_server: Any) -> int:
    
    controller = SequentialThinkingController()

    @mcp_server.tool()
    async def sequential_thinking(
        thought: str,
        next_step_tool_strategy: Dict[str, Any],
        next_thought_needed: bool = True,
        thought_number: int = 1,
        total_thoughts: Optional[int] = None,
        is_revision: bool = False,
        revises_thought: Optional[int] = None,
        branch_from_thought: Optional[int] = None,
        branch_id: Optional[str] = None,
        needs_more_thought: Optional[bool] = None,
    ) -> str:
        """
        [Cognitive Tool] 執行順序思考與推理 (Cognitive Engine vNext Adapter)。
        
        Args:
           thought: 思考內容
           next_step_tool_strategy: 下一步策略 (JSON: {intent, target_tool, reasoning...})
           next_thought_needed: 是否需要繼續
           thought_number: 當前步驟 (1-indexed)
           total_thoughts: 預估總數
           is_revision: 是否為修訂
           revises_thought: 修訂目標
           branch_from_thought: 分支來源
           branch_id: 分支 ID
        """
        try:
            # 兼容 dynamic args
            if needs_more_thought is not None:
                next_thought_needed = needs_more_thought

            result = await controller.think(
                thought=thought,
                next_step_tool_strategy=next_step_tool_strategy,
                next_thought_needed=next_thought_needed,
                thought_number=thought_number,
                total_thoughts=total_thoughts,
                is_revision=is_revision,
                revises_thought=revises_thought,
                branch_from_thought=branch_from_thought,
                branch_id=branch_id
            )
            
            if result.get("status") == "blocked":
                 return _dumps(result) # Preserve engine blocked message structure
            
            # Formatted successfully by controller or we wrap it here?
            # Controller returns a Dict that looks like:
            # { "status": "success", "thought_recorded": ..., "tool_hints": ... }
            # To strictly follow L5 output protocol, we might want to wrap it in 'data' or keep it flat if it complies.
            # The previous implementation returned flat JSON. For compatibility, we might need to keep it flat or migrate clients.
            # L5 suggests: { status, data: {...} }
            # Let's wrap it to strictly follow L5, BUT current clients might expect flat fields.
            # Decision: Return flat for now to minimize breaking changes, OR use _ok(data=...) if we update the protocol.
            # Given "Upgrade to L5", we should prefer the standard _ok wrapper.
            # However, the user prompt implies 'Standardized Output: Valid JSON'.
            # Let's use `_ok` which produces `{"status": "success", "data": ...}`.
            
            # Transformation:
            # Controller result: {"status": "success", "thought_recorded": {...}, "tool_hints": [...]}
            # Output: {"status": "success", "data": {"thought_recorded": ..., "tool_hints": ...}}
            
            data_payload = {k: v for k, v in result.items() if k != "status"}
            return _ok(data=data_payload)

        except Exception as e:
            logger.error("sequential_thinking_failed", error=str(e))
            return _err(str(e))

    @mcp_server.tool()
    async def reset_thinking_session() -> str:
        """[Cognitive Tool] 重置思考會話。"""
        return _ok(message="Session reset not implemented in vNext stateless mode")

    @mcp_server.tool()
    async def get_thinking_summary(format: str = "json") -> str:
        """[Cognitive Tool] 獲取思考總結。"""
        try:
            summary = await controller.get_summary(format)
            return _ok(data=summary)
        except Exception as e:
            return _err(str(e))

    return 3
