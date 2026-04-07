"""
認知引擎 vNext (L5 標準)。
====================================

認知過程的核心邏輯，管理思考鏈、分支與工具策略驗證。
整合了 SessionContext 與 CognitiveRepository。

公開介面：
- ThinkingEngine   — 會話範圍的低階引擎（異步），操作 SQLite cognitive_traces
- CognitiveEngine  — 控制平面 API 引擎（同步），管理 Session 生命週期
- get_engine()     — 取得當前請求的 ThinkingEngine 實例
"""

###
# [Imports]
###
import json
import uuid
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.utils import get_logger
from src.core.session import SessionManager, Session
from src.cognitive.repository import get_repository
from src.schemas.cognitive import (
    AddStepRequest, AddStepResponse, CreateSessionRequest,
    EngineConfig, ErrorDetail, Session as CognitiveSession,
    SessionStatus, SummaryFormat, ThoughtMode, ToolHint,
    ValidationDetail, ValidationReport, StepResult,
)

# 會話允許的最大思考步驟數（對應 EngineConfig.max_steps_per_session）
_MAX_STEPS_PER_SESSION = 500

logger = get_logger(__name__)


# ═══════════════════════════════════════════════════════════════
# Tool suggestion rules — (workflow, risk_level) → ToolHint list
# ═══════════════════════════════════════════════════════════════

_TOOL_SUGGESTIONS: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
    "/plan": {
        "p0": [
            {"hint": "Use sequential_thinking for structured planning", "tools": ["sequential_thinking", "govern_tool"], "reason": "P0 risk requires governance oversight before execution"},
            {"hint": "Run security scan before any action", "tools": ["security_tool", "govern_tool"], "reason": "P0 operations must pass security gate"},
        ],
        "p1": [
            {"hint": "Use sequential_thinking to decompose the plan", "tools": ["sequential_thinking"], "reason": "P1 standard development requires structured thinking"},
            {"hint": "Reference existing codebase patterns", "tools": ["search_tool", "memory_tool"], "reason": "Avoid duplicating existing implementations"},
        ],
        "p2": [
            {"hint": "Quick search for related patterns", "tools": ["search_tool"], "reason": "P2 low-risk task — lightweight reference check is sufficient"},
        ],
    },
    "/bugfix": {
        "p0": [
            {"hint": "Capture full stack trace and reproduce in isolation", "tools": ["debugging_tool", "sequential_thinking"], "reason": "Critical bugs require systematic root-cause analysis"},
            {"hint": "Verify fix does not regress other sessions", "tools": ["quality_tool", "govern_tool"], "reason": "P0 fix must pass regression gate"},
        ],
        "p1": [
            {"hint": "Inspect relevant cognitive traces for error patterns", "tools": ["debugging_tool", "search_tool"], "reason": "Trace review accelerates root-cause identification"},
            {"hint": "Write regression test after fixing", "tools": ["quality_tool"], "reason": "Prevent recurrence of the same bug"},
        ],
        "p2": [
            {"hint": "Search for similar past fixes in codebase", "tools": ["search_tool", "memory_tool"], "reason": "Reuse existing fix patterns where applicable"},
        ],
    },
    "/refactor": {
        "p0": [
            {"hint": "Shadow Protocol — isolate changes from production path", "tools": ["git_tool", "govern_tool"], "reason": "P0 refactor touching core paths requires isolation"},
            {"hint": "Full dependency graph analysis before touching any file", "tools": ["search_tool", "sequential_thinking"], "reason": "Core refactors carry high blast-radius risk"},
        ],
        "p1": [
            {"hint": "Map all call sites before renaming or moving", "tools": ["search_tool", "sequential_thinking"], "reason": "Refactors must not break undiscovered callers"},
            {"hint": "Commit to a rollback checkpoint before starting", "tools": ["git_tool"], "reason": "Ensures reversibility for mid-refactor failures"},
        ],
        "p2": [
            {"hint": "Identify dead code and unused imports first", "tools": ["search_tool"], "reason": "Low-risk cleanup should start with safe removals"},
        ],
    },
}

_DEFAULT_TOOL_SUGGESTIONS: Dict[str, List[Dict[str, Any]]] = {
    "p0": [
        {"hint": "Engage governance check before proceeding", "tools": ["govern_tool"], "reason": "All P0 operations require governance approval"},
        {"hint": "Document the action intent before execution", "tools": ["sequential_thinking"], "reason": "Irreversible operations require explicit intent declaration"},
    ],
    "p1": [
        {"hint": "Use sequential_thinking for structured reasoning", "tools": ["sequential_thinking"], "reason": "P1 tasks benefit from explicit step-by-step planning"},
    ],
    "p2": [
        {"hint": "Search for existing solutions before implementing", "tools": ["search_tool"], "reason": "Avoid re-implementing what already exists"},
    ],
}

class ThinkingEngine:
    """
    會話範圍 (Session-scoped) 的認知引擎。
    """
    
    def __init__(self, session: Session):
        self.session = session
        
    @property
    async def repo(self):
        return await get_repository()

    async def add_step(self, request: AddStepRequest) -> StepResult:
        """
        記錄一個新的思考步驟 (L5)。
        強制執行不變量檢查並儲存至 SQLite。
        """
        repo = await self.repo
        
        # 1. 不變量完整性檢查 (Invariant Integrity Checks)
        await self._check_invariants(request, repo)

        # 2. 分配 ID 與 Metadata
        step_id = str(uuid.uuid4())
        timestamp = time.time()
        
        # 更新會話狀態 (用於政策閘道 Policy Gates)
        self.session.thought_count += 1
        
        # 3. 持久化思考框架 (Cognitive Trace)
        # 我們需要序列化請求/框架以存儲在 DB 中
        # 將 AddStepRequest 映射到 DB schema 欄位
        await repo.db.execute_write(
            """
            INSERT INTO cognitive_traces (
                id, mission_id, session_id, timestamp, 
                thought_number, thought_content, tool_strategy, 
                is_revision, revises_thought_id
            ) VALUES (:id, :mid, :sid, :ts, :num, :content, :strat, :rev, :rev_id)
            """,
            {
                "id": step_id,
                "mid": self.session.mission_id,
                "sid": self.session.session_id,
                "ts": datetime.fromtimestamp(timestamp).isoformat(),
                "num": request.frame.thought_number if hasattr(request.frame, 'thought_number') else 0, # 應由系統管理
                "content": request.raw_thought,
                "strat": json.dumps(request.next_step_tool_strategy.model_dump() if request.next_step_tool_strategy else {}, ensure_ascii=False),
                "rev": request.mode == ThoughtMode.REVISION,
                "rev_id": request.revises_step_id
            }
        )
        
        # 4. 生成工具推薦 (存根 / 邏輯)
        tool_hints = self._generate_tool_hints(request)
        
        return StepResult(
            step_id=step_id,
            status="success",
            tool_hints=tool_hints
        )

    async def _check_invariants(self, request: AddStepRequest, repo) -> None:
        """
        執行 add_step 前的不變量完整性檢查。

        驗證以下四項不變量：
        1. 會話容量上限：thought_count 未超過 _MAX_STEPS_PER_SESSION。
        2. REVISION 模式一致性：mode 為 REVISION 時 revises_step_id 必須提供，反之亦然。
        3. REVISION 目標存在性：revises_step_id 指向的步驟必須存在於同一 session。
        4. BRANCH 模式一致性：branch_from_step_id 提供時 mode 必須為 BRANCH。

        Args:
            request: 當前的 AddStepRequest。
            repo: 已初始化的 CognitiveRepository 實例。

        Raises:
            ValueError: 任一不變量被違反時拋出，並附帶描述性錯誤訊息。
        """
        # --- 不變量 1：會話容量上限 ---
        # thought_count 在 hydrate_session 後已同步；此時尚未遞增，故比較 >=
        if self.session.thought_count >= _MAX_STEPS_PER_SESSION:
            raise ValueError(
                f"invariant_violated: session capacity exceeded — "
                f"session_id={self.session.session_id!r}, "
                f"thought_count={self.session.thought_count}, "
                f"max={_MAX_STEPS_PER_SESSION}"
            )

        # --- 不變量 2：REVISION 模式一致性 ---
        is_revision_mode = request.mode == ThoughtMode.REVISION
        has_revises_id = bool(request.revises_step_id)

        if is_revision_mode and not has_revises_id:
            raise ValueError(
                "invariant_violated: mode is REVISION but revises_step_id is absent — "
                "a revision step must reference the step it supersedes"
            )

        if has_revises_id and not is_revision_mode:
            raise ValueError(
                f"invariant_violated: revises_step_id={request.revises_step_id!r} "
                f"is provided but mode is {request.mode.value!r} (expected REVISION)"
            )

        # --- 不變量 3：REVISION 目標存在性 ---
        # 僅在 revises_step_id 非空時才查詢 DB，避免不必要的 I/O
        if has_revises_id:
            result = await repo.db.execute_query(
                """
                SELECT id FROM cognitive_traces
                WHERE id = :target_id AND session_id = :sid
                LIMIT 1
                """,
                {
                    "target_id": request.revises_step_id,
                    "sid": self.session.session_id,
                }
            )
            target_exists = bool(result and result.get("results"))
            if not target_exists:
                logger.warning(
                    "invariant_revision_target_not_found",
                    session_id=self.session.session_id,
                    revises_step_id=request.revises_step_id,
                )
                raise ValueError(
                    f"invariant_violated: revision target not found in current session — "
                    f"revises_step_id={request.revises_step_id!r}, "
                    f"session_id={self.session.session_id!r}"
                )

        # --- 不變量 4：BRANCH 模式一致性 ---
        has_branch_origin = bool(request.branch_from_step_id)
        is_branch_mode = request.mode == ThoughtMode.BRANCH

        if has_branch_origin and not is_branch_mode:
            raise ValueError(
                f"invariant_violated: branch_from_step_id={request.branch_from_step_id!r} "
                f"is provided but mode is {request.mode.value!r} (expected BRANCH)"
            )

    def _generate_tool_hints(self, request: AddStepRequest) -> List[Any]:
        """
        基於意圖生成 L5 工具推薦。
        """
        hints = []
        strategy = request.next_step_tool_strategy
        if strategy and strategy.intent:
             # 範例邏輯
             if "search" in strategy.intent.lower():
                 hints.append({"tool": "search_tool", "confidence": 0.9})
             elif "debug" in strategy.intent.lower():
                 hints.append({"tool": "debugging_tool", "confidence": 0.95})
        return hints

    async def hydrate_session(self) -> int:
        """
        從 SQLite 軌跡中還原會話狀態 (Phase 3.6)。
        用於恢復暫停的會話或崩潰恢復。
        Returns:
            int: 還原的思考數量。
        """
        repo = await self.repo
        res = await repo.db.execute_query(
            "SELECT COUNT(*) as count FROM cognitive_traces WHERE session_id = :sid",
            {"sid": self.session.session_id}
        )
        if res and res["results"]:
            count = res["results"][0]["count"]
            self.session.thought_count = count
            logger.info("session_hydrated", session_id=self.session.session_id, thoughts=count)
            return count
        return 0

    async def get_summary(self, format: SummaryFormat) -> Dict[str, Any]:
        """
        從 SQLite 檢索會話總結。
        """
        repo = await get_repository()
        # 查詢軌跡
        res = await repo.db.execute_query(
            "SELECT * FROM cognitive_traces WHERE session_id = :sid ORDER BY timestamp ASC",
            {"sid": self.session.session_id}
        )
        triggers = res["results"]
        
        # 格式化邏輯
        return {
            "session_id": self.session.session_id,
            "total_steps": len(triggers),
            "traces": triggers
        }

async def get_engine() -> ThinkingEngine:
    """獲取當前會話的引擎。"""
    session = SessionManager.get_or_create()
    return ThinkingEngine(session)


# ═══════════════════════════════════════════════════════════════════════════
# CognitiveEngine — Control-Plane API Engine (synchronous, session-manager)
# ═══════════════════════════════════════════════════════════════════════════

class CognitiveEngine:
    """
    控制平面認知引擎。

    提供認知工作階段（Session）的完整 CRUD 生命週期管理，以及
    步驟記錄、摘要查詢、不變量驗證和工具推薦功能。

    設計原則：
    - 工作階段狀態以 dict 持久於記憶體中（本程序生命週期範圍）。
    - 工具推薦與驗證為純同步計算，不依賴外部 I/O。
    - 步驟追蹤委派給 CognitiveRepository（透過 ThinkingEngine，非同步）；
      若需要同步調用請在非同步路由中改用 await。
    - 此類不持有 DB 連線，外部依賴（config）透過建構子注入。
    """

    def __init__(self, repo: Any, config: EngineConfig) -> None:
        self._repo = repo
        self._config = config
        # session_id → CognitiveSession（Pydantic schema 物件）
        self._sessions: Dict[str, CognitiveSession] = {}

    # ─── Session CRUD ────────────────────────────────────────────

    def create_session(self, req: CreateSessionRequest) -> CognitiveSession:
        """
        建立新的認知工作階段。

        Args:
            req: 包含 title、mission_id、workflow、risk_level 的請求。

        Returns:
            新建的 CognitiveSession（狀態為 ACTIVE）。
        """
        now = datetime.now(timezone.utc)
        session = CognitiveSession(
            sessionId=str(uuid.uuid4()),
            title=req.title,
            missionId=req.mission_id,
            workflow=req.workflow,
            riskLevel=req.risk_level,
            createdAt=now,
            updatedAt=now,
            status=SessionStatus.ACTIVE,
        )
        self._sessions[session.session_id] = session
        logger.info(
            "cognitive_session_created",
            session_id=session.session_id,
            title=session.title,
        )
        return session

    def list_sessions(self) -> List[CognitiveSession]:
        """
        回傳所有工作階段清單，依建立時間降序排列。

        Returns:
            CognitiveSession 清單。
        """
        return sorted(
            self._sessions.values(),
            key=lambda s: s.created_at,
            reverse=True,
        )

    def get_session(self, session_id: str) -> Optional[CognitiveSession]:
        """
        依 session_id 取得工作階段。

        Args:
            session_id: 目標工作階段 ID。

        Returns:
            CognitiveSession 若存在，否則回傳 None。
        """
        return self._sessions.get(session_id)

    def close_session(self, session_id: str) -> Optional[CognitiveSession]:
        """
        將工作階段標記為 CLOSED。

        Args:
            session_id: 目標工作階段 ID。

        Returns:
            更新後的 CognitiveSession 若存在，否則回傳 None。
        """
        session = self._sessions.get(session_id)
        if not session:
            return None

        closed = session.model_copy(update={
            "status": SessionStatus.CLOSED,
            "updated_at": datetime.now(timezone.utc),
        })
        self._sessions[session_id] = closed
        logger.info("cognitive_session_closed", session_id=session_id)
        return closed

    # ─── Step Management ─────────────────────────────────────────

    def add_step(self, session_id: str, req: AddStepRequest) -> AddStepResponse:
        """
        向工作階段新增思考步驟，執行政策閘門檢查。

        Args:
            session_id: 目標工作階段 ID。
            req: 思考步驟請求。

        Returns:
            AddStepResponse，包含 ok 旗標和可選的 error 詳情。
        """
        session = self._sessions.get(session_id)
        if not session:
            return AddStepResponse(
                ok=False,
                error=ErrorDetail(
                    code="SESSION_NOT_FOUND",
                    message=f"Session '{session_id}' does not exist",
                ),
            )

        if session.status == SessionStatus.CLOSED:
            return AddStepResponse(
                ok=False,
                error=ErrorDetail(
                    code="SESSION_CLOSED",
                    message=f"Session '{session_id}' is closed and no longer accepts steps",
                ),
            )

        return AddStepResponse(ok=True)

    def get_steps(self, session_id: str) -> List[Any]:
        """
        取得工作階段的所有步驟。

        步驟持久化於 SQLite（ThinkingEngine 非同步路徑），
        此同步方法回傳空清單作為控制平面的預設值。
        完整步驟資料應透過非同步端點或 ThinkingEngine 取得。

        Args:
            session_id: 目標工作階段 ID。

        Returns:
            空清單（步驟資料由非同步 ThinkingEngine 管理）。
        """
        return []

    # ─── Summary & Trace ─────────────────────────────────────────

    def get_summary(self, session_id: str, format: SummaryFormat) -> Dict[str, Any]:
        """
        取得工作階段摘要。

        Args:
            session_id: 目標工作階段 ID。
            format: 輸出格式（JSON / TEXT / MERMAID）。

        Returns:
            含摘要資訊的 dict；若工作階段不存在，回傳含 "error" 鍵的 dict。
        """
        session = self._sessions.get(session_id)
        if not session:
            return {"error": f"Session '{session_id}' not found"}

        summary: Dict[str, Any] = {
            "session_id": session_id,
            "title": session.title,
            "status": session.status.value,
            "workflow": session.workflow,
            "risk_level": session.risk_level.value if session.risk_level else None,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
        }

        if format == SummaryFormat.TEXT:
            lines = [
                f"Session: {session.title} ({session_id})",
                f"Status: {session.status.value}",
                f"Workflow: {session.workflow or 'N/A'}",
                f"Risk Level: {session.risk_level.value if session.risk_level else 'N/A'}",
                f"Created: {session.created_at.isoformat()}",
            ]
            return {"text": "\n".join(lines), **summary}

        if format == SummaryFormat.MERMAID:
            node_id = session_id.replace("-", "_")
            mermaid = (
                f"graph TD\n"
                f"  {node_id}[\"{session.title}\"]\n"
                f"  {node_id} -->|{session.status.value}| END[end]"
            )
            return {"mermaid": mermaid, **summary}

        return summary

    def get_trace(self, session_id: str) -> Optional[Any]:
        """
        取得工作階段的根軌跡節點。

        完整軌跡由 ThinkingEngine（非同步）維護，
        控制平面此方法回傳 None 表示無快取軌跡。

        Args:
            session_id: 目標工作階段 ID。

        Returns:
            None（軌跡資料由非同步 ThinkingEngine 管理）。
        """
        return None

    # ─── Validation ──────────────────────────────────────────────

    def validate(self, session_id: str, level: str) -> ValidationReport:
        """
        驗證工作階段的不變量完整性。

        驗證規則依 level 分層：
        - "basic"   : 工作階段存在性 + 狀態合法性
        - "strict"  : 以上 + risk_level 必須設定 + title 非空
        - 其他值視同 "basic"

        Args:
            session_id: 目標工作階段 ID。
            level: 驗證等級字串（"basic" | "strict"）。

        Returns:
            ValidationReport 含 ok 旗標、違規清單和改善建議。
        """
        violations: List[ValidationDetail] = []
        recommendations: List[str] = []
        active_invariants: List[str] = ["session_exists", "status_valid"]

        # --- Invariant: session_exists ---
        session = self._sessions.get(session_id)
        if not session:
            violations.append(ValidationDetail(
                code="SESSION_NOT_FOUND",
                message=f"Session '{session_id}' does not exist in engine registry",
                stepId=None,
            ))
            return ValidationReport(
                ok=False,
                invariants=active_invariants,
                violations=violations,
                recommendations=["Create the session before validating it"],
            )

        # --- Invariant: status_valid ---
        if session.status not in (SessionStatus.ACTIVE, SessionStatus.CLOSED):
            violations.append(ValidationDetail(
                code="INVALID_STATUS",
                message=f"Session status '{session.status}' is not a recognised value",
                stepId=None,
            ))

        if level == "strict":
            active_invariants += ["risk_level_set", "title_non_empty"]

            # --- Invariant: risk_level_set ---
            if not session.risk_level:
                violations.append(ValidationDetail(
                    code="MISSING_RISK_LEVEL",
                    message="Session does not have a risk_level assigned",
                    stepId=None,
                ))
                recommendations.append(
                    "Set risk_level to p0, p1, or p2 when creating high-stakes sessions"
                )

            # --- Invariant: title_non_empty ---
            if not session.title or not session.title.strip():
                violations.append(ValidationDetail(
                    code="EMPTY_TITLE",
                    message="Session title must not be empty",
                    stepId=None,
                ))
                recommendations.append("Provide a descriptive title when creating the session")

        is_ok = len(violations) == 0
        if is_ok and not recommendations:
            recommendations.append(
                "Session is valid. Proceed with adding steps." if session.status == SessionStatus.ACTIVE
                else "Session is closed. No further steps should be added."
            )

        return ValidationReport(
            ok=is_ok,
            invariants=active_invariants,
            violations=violations,
            recommendations=recommendations,
        )

    # ─── Tool Suggestions ────────────────────────────────────────

    def suggest_tools(self, workflow: str, risk_level: str) -> List[ToolHint]:
        """
        根據工作流程與風險等級推薦工具集。

        推薦策略：
        1. 從精確匹配表（workflow × risk_level）取得特定規則。
        2. 若無精確匹配 workflow，從預設規則表取得 risk_level 通用建議。
        3. 合併兩層結果並去除重複工具組合，回傳 ToolHint 清單。

        Args:
            workflow: 工作流程名稱（e.g. "/plan", "/bugfix", "/refactor"）。
            risk_level: 風險等級字串（"p0" | "p1" | "p2"；不區分大小寫）。

        Returns:
            ToolHint 清單（可能為空列表，若 workflow 和 risk_level 均無匹配規則）。
        """
        normalised_risk = risk_level.lower().strip()
        normalised_workflow = workflow.strip().lower()

        collected: List[Dict[str, Any]] = []

        # Layer 1: workflow-specific rules
        workflow_rules = _TOOL_SUGGESTIONS.get(normalised_workflow, {})
        collected.extend(workflow_rules.get(normalised_risk, []))

        # Layer 2: default rules (supplement when no workflow-specific match was found)
        if not collected:
            collected.extend(_DEFAULT_TOOL_SUGGESTIONS.get(normalised_risk, []))

        # Deduplicate by frozenset of tools to avoid identical suggestions
        seen_tool_sets: set = set()
        hints: List[ToolHint] = []
        for item in collected:
            tool_key = frozenset(item.get("tools", []))
            if tool_key not in seen_tool_sets:
                seen_tool_sets.add(tool_key)
                hints.append(ToolHint(
                    hint=item["hint"],
                    tools=item["tools"],
                    reason=item["reason"],
                ))

        logger.info(
            "tool_suggestions_generated",
            workflow=workflow,
            risk_level=risk_level,
            hint_count=len(hints),
        )
        return hints
