"""
複合 Runtime 工具 (Composite Runtime Tool)
==========================================
暴露 .md 行為管理系統為 MCP 工具。
支援查詢、修改、驗證 runtime/ 目錄下的 Agent/Policy/Workflow 定義。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Literal, Optional

from src.utils import get_logger
from src.runtime.parser import MarkdownBehaviorParser, ParseError, ValidationError
from src.runtime.watcher import RuntimeWatcher
from src.runtime.models import (
    AgentDefinition,
    DefinitionKind,
    PolicyDefinition,
    RuntimeManifest,
    WorkflowDefinition,
)

logger = get_logger(__name__)

# ═══════════════════════════════════════════
# Module-level singleton
# ═══════════════════════════════════════════

_watcher: Optional[RuntimeWatcher] = None
_parser: Optional[MarkdownBehaviorParser] = None

RuntimeAction = Literal[
    "info",
    "list_agents",
    "list_policies",
    "list_workflows",
    "get_definition",
    "update_definition",
    "create_agent",
    "validate",
    "reload",
]

AGENT_TEMPLATE = """---
# ═══════════════════════════════════════════
# Agent Definition v4.0 — Agent Runtime MCP
# ═══════════════════════════════════════════
kind: agent
name: {name}
display_name: {display_name}
description: {description}
version: "4.0"
tags: []

triggers:
  keywords: []
  regex: []
  intent: []

decision_rules:
  priority: 50
  conditions: []
  conflicts_with: []
  fallback_to: null

governance:
  invariants: []
  checklist: []
  risk_level: medium
  requires_approval: false

capabilities:
  tools_allowed: []
  tools_denied: []
  max_iterations: 10

output:
  format: markdown
  language: zh-TW
  include_diagram: false
---
# IDENTITY: {display_name}

(在此描述 Agent 的角色與行為...)

## 協議與鐵律 (INVARIANTS)

(在此列出必須遵守的規則...)

## 思考順序

(在此描述思維步驟...)

## 工具箱 (TOOL BELT)

(在此列出可用工具...)
"""


def _get_runtime_dir() -> Path:
    """取得 runtime/ 目錄路徑"""
    # Try relative to project root first
    candidates = [
        Path("runtime"),
        Path(__file__).parent.parent.parent.parent / "runtime",
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]  # Default


def _ensure_initialized() -> tuple[MarkdownBehaviorParser, RuntimeWatcher]:
    """確保 parser 和 watcher 已初始化"""
    global _parser, _watcher

    if _parser is None:
        runtime_dir = _get_runtime_dir()
        _parser = MarkdownBehaviorParser(runtime_dir=runtime_dir)

    if _watcher is None:
        runtime_dir = _get_runtime_dir()
        _watcher = RuntimeWatcher(runtime_dir=str(runtime_dir))
        _watcher.start()

    return _parser, _watcher


# ═══════════════════════════════════════════
# Action Handlers
# ═══════════════════════════════════════════

async def _handle_info(params: Dict[str, Any]) -> Any:
    """回傳 Server 完整能力清單"""
    parser, watcher = _ensure_initialized()
    manifest = watcher.manifest
    if manifest is None:
        manifest = parser.scan_all()

    return manifest.to_summary()


async def _handle_list_agents(params: Dict[str, Any]) -> Any:
    """列出所有 Agent 定義"""
    parser, watcher = _ensure_initialized()
    manifest = watcher.manifest or parser.scan_all()

    agents = []
    for agent in manifest.agents.values():
        agents.append({
            "name": agent.name,
            "display_name": agent.display_name,
            "description": agent.description,
            "version": agent.version,
            "tags": agent.tags,
            "priority": agent.decision_rules.priority,
            "risk_level": agent.governance.risk_level.value,
            "tools_allowed": agent.capabilities.tools_allowed,
        })

    return {"agents": agents, "count": len(agents)}


async def _handle_list_policies(params: Dict[str, Any]) -> Any:
    """列出所有治理規則"""
    parser, watcher = _ensure_initialized()
    manifest = watcher.manifest or parser.scan_all()

    policies = []
    for policy in manifest.policies.values():
        policies.append({
            "name": policy.name,
            "display_name": policy.display_name,
            "scope": policy.scope,
            "enforcement": policy.enforcement.value,
            "rules_count": len(policy.rules),
            "rules": [{"id": r.id, "severity": r.severity} for r in policy.rules],
        })

    return {"policies": policies, "count": len(policies)}


async def _handle_list_workflows(params: Dict[str, Any]) -> Any:
    """列出所有工作流程"""
    parser, watcher = _ensure_initialized()
    manifest = watcher.manifest or parser.scan_all()

    workflows = []
    for wf in manifest.workflows.values():
        workflows.append({
            "name": wf.name,
            "display_name": wf.display_name,
            "description": wf.description,
            "steps_count": len(wf.steps),
            "steps": [{"id": s.id, "name": s.name} for s in wf.steps],
        })

    return {"workflows": workflows, "count": len(workflows)}


async def _handle_get_definition(params: Dict[str, Any]) -> Any:
    """取得某個 .md 的完整內容"""
    kind = params.get("kind")  # "agent" | "policy" | "workflow"
    name = params.get("name")
    if not kind or not name:
        raise ValueError("需要 'kind' 和 'name' 參數")

    parser, watcher = _ensure_initialized()
    manifest = watcher.manifest or parser.scan_all()

    definition = manifest.get_definition(kind, name)
    if definition is None:
        raise ValueError(f"找不到定義: kind={kind}, name={name}")

    # Return full model as dict + body
    data = definition.model_dump(exclude={"loaded_at"})
    data["body"] = definition.body
    return data


async def _handle_update_definition(params: Dict[str, Any]) -> Any:
    """修改某個 .md 的內容（觸發熱重載）"""
    kind = params.get("kind")
    name = params.get("name")
    content = params.get("content")

    if not kind or not name or not content:
        raise ValueError("需要 'kind', 'name', 'content' 參數")

    parser, watcher = _ensure_initialized()

    # Resolve file path
    kind_dir_map = {
        "agent": "agents",
        "policy": "policies",
        "workflow": "workflows",
    }
    subdir = kind_dir_map.get(kind)
    if not subdir:
        raise ValueError(f"Unknown kind: {kind}")

    file_path = parser.runtime_dir / subdir / f"{name}.md"

    # Validate new content before writing
    try:
        parser.parse_content(content, kind_hint=kind)
    except (ParseError, ValidationError) as e:
        return {"updated": False, "error": f"Validation failed: {e}"}

    # Write
    file_path.write_text(content, encoding="utf-8")

    # Force reload
    manifest = watcher.reload()

    return {
        "updated": True,
        "path": str(file_path),
        "message": f"定義 {kind}/{name} 已更新，熱重載完成",
    }


async def _handle_create_agent(params: Dict[str, Any]) -> Any:
    """從模板建立新的 Agent 定義"""
    name = params.get("name")
    display_name = params.get("display_name", name or "New Agent")
    description = params.get("description", "")

    if not name:
        raise ValueError("需要 'name' 參數")

    parser, watcher = _ensure_initialized()

    # Check if already exists
    file_path = parser.runtime_dir / "agents" / f"{name}.md"
    if file_path.exists():
        raise ValueError(f"Agent '{name}' already exists at {file_path}")

    # Generate from template
    content = AGENT_TEMPLATE.format(
        name=name,
        display_name=display_name,
        description=description,
    )

    file_path.write_text(content, encoding="utf-8")

    # Reload
    manifest = watcher.reload()

    return {
        "created": True,
        "path": str(file_path),
        "message": f"Agent '{name}' 已建立",
    }


async def _handle_validate(params: Dict[str, Any]) -> Any:
    """驗證 .md 格式是否正確"""
    kind = params.get("kind")
    name = params.get("name")
    content = params.get("content")

    parser, _ = _ensure_initialized()

    # If content provided, validate that directly
    if content:
        try:
            definition = parser.parse_content(content, kind_hint=kind)
            return {
                "valid": True,
                "kind": definition.kind.value,
                "name": definition.name,
                "version": definition.version,
            }
        except (ParseError, ValidationError) as e:
            return {"valid": False, "error": str(e)}

    # Otherwise validate by file path
    if not kind or not name:
        raise ValueError("需要 'kind' + 'name' 或 'content' 參數")

    kind_dir_map = {"agent": "agents", "policy": "policies", "workflow": "workflows"}
    subdir = kind_dir_map.get(kind)
    if not subdir:
        raise ValueError(f"Unknown kind: {kind}")

    file_path = parser.runtime_dir / subdir / f"{name}.md"
    return parser.validate_file(file_path)


async def _handle_reload(params: Dict[str, Any]) -> Any:
    """手動觸發完整重載"""
    _, watcher = _ensure_initialized()
    manifest = watcher.reload()
    return {
        "reloaded": True,
        "summary": manifest.to_summary(),
    }


# ═══════════════════════════════════════════
# Registration
# ═══════════════════════════════════════════

def register_runtime_tool(mcp_server: Any) -> int:

    @mcp_server.tool()
    async def runtime_tool(
        action: RuntimeAction,
        params: Dict[str, Any] = {},
    ) -> str:
        """
        [Composite Runtime Tool] 管理 .md 行為定義系統。

        Args:
            action: 操作類型
                - info: 回傳 Server 完整能力清單 (agents, policies, workflows)
                - list_agents: 列出所有 Agent 定義
                - list_policies: 列出所有治理規則
                - list_workflows: 列出所有工作流程
                - get_definition: 取得某個 .md 的完整內容 (params: {kind, name})
                - update_definition: 修改某個 .md (params: {kind, name, content})
                - create_agent: 從模板建立新 Agent (params: {name, display_name?, description?})
                - validate: 驗證 .md 格式 (params: {kind?, name?, content?})
                - reload: 手動觸發完整重載
            params: 各操作所需的參數字典

        Returns:
            JSON 格式的操作結果
        """
        handlers = {
            "info": _handle_info,
            "list_agents": _handle_list_agents,
            "list_policies": _handle_list_policies,
            "list_workflows": _handle_list_workflows,
            "get_definition": _handle_get_definition,
            "update_definition": _handle_update_definition,
            "create_agent": _handle_create_agent,
            "validate": _handle_validate,
            "reload": _handle_reload,
        }

        handler = handlers.get(action)
        if not handler:
            return json.dumps({
                "status": "error",
                "error": f"Unknown action: {action}",
            }, ensure_ascii=False)

        try:
            result = await handler(params)

            if isinstance(result, (dict, list)):
                return json.dumps({
                    "status": "success",
                    "action": action,
                    "data": result,
                }, ensure_ascii=False, indent=2)

            return json.dumps({
                "status": "success",
                "action": action,
                "output": str(result),
            }, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error("runtime_tool_error", action=action, error=str(e))
            return json.dumps({
                "status": "error",
                "action": action,
                "error": str(e),
            }, ensure_ascii=False)

    return 1
