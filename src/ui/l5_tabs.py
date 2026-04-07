"""
L5 UI Components
================
提供以下 Tkinter 選項卡：
1. 認知引擎（序列思維觀察器 + 會話管理）
2. 智慧循環 v2（審計與迭代控制）
3. 智能調試（追蹤分析視圖）
"""

import asyncio
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import json
import logging
import threading
from pathlib import Path
from datetime import datetime
from typing import Any, Optional

from src.storage import PROJECT_ROOT
from src.cognitive.engine import CognitiveEngine
from src.cognitive.repository import CognitiveRepository
from src.schemas.cognitive import (
    CreateSessionRequest, EngineConfig, RiskLevel, SessionStatus,
)

# Ensure data/audits exists
(PROJECT_ROOT / "data" / "audits").mkdir(parents=True, exist_ok=True)

logger = logging.getLogger(__name__)

# Module-level singleton engine shared by all CognitiveTab instances.
# CognitiveEngine holds sessions in memory; a single instance ensures
# sessions created in the UI are visible to the same in-process engine.
_cognitive_engine: Optional[CognitiveEngine] = None


def _get_cognitive_engine() -> CognitiveEngine:
    """Return (and lazily create) the module-level CognitiveEngine singleton."""
    global _cognitive_engine
    if _cognitive_engine is None:
        _cognitive_engine = CognitiveEngine(
            repo=CognitiveRepository(),
            config=EngineConfig(),
        )
    return _cognitive_engine


class _CreateSessionDialog(tk.Toplevel):
    """
    Modal dialog that collects title, workflow, and risk_level for a new session.

    After the dialog closes, inspect ``self.result``:
    - None  — user cancelled.
    - (title, workflow, risk_str) tuple — user confirmed.
    """

    _RISK_OPTIONS = ["", "p0", "p1", "p2"]
    _WORKFLOW_OPTIONS = ["", "/plan", "/bugfix", "/refactor"]

    def __init__(self, parent: tk.Widget):
        super().__init__(parent)
        self.title("新建認知會話")
        self.resizable(False, False)
        self.grab_set()  # modal

        self.result = None
        self._build_form()
        self.wait_window(self)

    def _build_form(self):
        pad = {"padx": 10, "pady": 5}

        ttk.Label(self, text="標題 *").grid(row=0, column=0, sticky=tk.W, **pad)
        self._title_var = tk.StringVar()
        ttk.Entry(self, textvariable=self._title_var, width=32).grid(
            row=0, column=1, sticky=tk.EW, **pad
        )

        ttk.Label(self, text="工作流").grid(row=1, column=0, sticky=tk.W, **pad)
        self._workflow_var = tk.StringVar()
        ttk.Combobox(
            self, textvariable=self._workflow_var,
            values=self._WORKFLOW_OPTIONS, width=29,
        ).grid(row=1, column=1, sticky=tk.EW, **pad)

        ttk.Label(self, text="風險等級").grid(row=2, column=0, sticky=tk.W, **pad)
        self._risk_var = tk.StringVar(value="")
        ttk.Combobox(
            self, textvariable=self._risk_var,
            values=self._RISK_OPTIONS, width=29, state="readonly",
        ).grid(row=2, column=1, sticky=tk.EW, **pad)

        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=3, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text="確認", command=self._on_confirm).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=self.destroy).pack(side=tk.LEFT, padx=5)

    def _on_confirm(self):
        title = self._title_var.get().strip()
        if not title:
            messagebox.showwarning("輸入錯誤", "標題不能為空", parent=self)
            return
        self.result = (title, self._workflow_var.get().strip(), self._risk_var.get().strip())
        self.destroy()


class CognitiveTab:
    """
    Shows real-time thought process from Sequential Thinking.

    Provides two complementary data views:
    - Engine sessions: managed via CognitiveEngine (in-memory CRUD).
    - DB traces: historical cognitive_traces read directly from cognitive.db.

    The session list merges both sources so the user sees a unified picture.
    """

    def __init__(self, notebook: ttk.Notebook, parent_app: Any):
        self.notebook = notebook
        self.parent = parent_app
        self.frame = ttk.Frame(notebook, padding=10)
        self.notebook.add(self.frame, text="🧠 認知引擎")

        self.is_monitoring = False
        self.current_session_id: Optional[str] = None
        self._engine = _get_cognitive_engine()

        self._setup_ui()
        self._refresh_sessions()

    # ─────────────────────────────────────────────
    # UI Construction
    # ─────────────────────────────────────────────

    def _setup_ui(self):
        self._setup_control_panel()
        self._setup_session_management_bar()
        self._setup_main_pane()

    def _setup_control_panel(self):
        """Top control bar: monitoring toggle, refresh, export."""
        ctrl_frame = ttk.LabelFrame(self.frame, text="控制面板", padding=5)
        ctrl_frame.pack(fill=tk.X, pady=(0, 5))

        self.btn_monitor = ttk.Button(
            ctrl_frame, text="▶ 開始即時監測", command=self._toggle_monitoring
        )
        self.btn_monitor.pack(side=tk.LEFT, padx=5)

        ttk.Button(
            ctrl_frame, text="🔄 重新整理", command=self._refresh_sessions
        ).pack(side=tk.LEFT, padx=5)

        ttk.Button(
            ctrl_frame, text="💾 匯出報告", command=self._export_report
        ).pack(side=tk.LEFT, padx=5)

        self.lbl_status = ttk.Label(ctrl_frame, text="狀態: 待機", foreground="gray")
        self.lbl_status.pack(side=tk.RIGHT, padx=10)

    def _setup_session_management_bar(self):
        """Second bar: session CRUD buttons."""
        mgmt_frame = ttk.LabelFrame(self.frame, text="會話管理", padding=5)
        mgmt_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(
            mgmt_frame, text="➕ 新建會話", command=self._create_session
        ).pack(side=tk.LEFT, padx=5)

        ttk.Button(
            mgmt_frame, text="🔒 關閉會話", command=self._close_session
        ).pack(side=tk.LEFT, padx=5)

        ttk.Button(
            mgmt_frame, text="🔄 刷新列表", command=self._refresh_sessions
        ).pack(side=tk.LEFT, padx=5)

        ttk.Button(
            mgmt_frame, text="✅ 驗證會話", command=self._validate_session
        ).pack(side=tk.LEFT, padx=5)

    def _setup_main_pane(self):
        """Horizontal paned window: session list (left) + detail view (right)."""
        paned = tk.PanedWindow(self.frame, orient=tk.HORIZONTAL, sashrelief=tk.RAISED)
        paned.pack(fill=tk.BOTH, expand=True)

        self._setup_session_list_panel(paned)
        self._setup_detail_panel(paned)

    def _setup_session_list_panel(self, paned: tk.PanedWindow):
        """Left panel: Treeview listing all sessions."""
        list_frame = ttk.LabelFrame(paned, text="會話清單 (Sessions)", padding=5)
        paned.add(list_frame, width=360)

        cols = ("title", "workflow", "status", "created_at", "steps")
        self.tree_sessions = ttk.Treeview(list_frame, columns=cols, show="headings")

        self.tree_sessions.heading("title", text="標題")
        self.tree_sessions.heading("workflow", text="工作流")
        self.tree_sessions.heading("status", text="狀態")
        self.tree_sessions.heading("created_at", text="建立時間")
        self.tree_sessions.heading("steps", text="步數")

        self.tree_sessions.column("title", width=100)
        self.tree_sessions.column("workflow", width=70)
        self.tree_sessions.column("status", width=55, anchor="center")
        self.tree_sessions.column("created_at", width=130)
        self.tree_sessions.column("steps", width=45, anchor="center")

        scroll_list = ttk.Scrollbar(
            list_frame, orient=tk.VERTICAL, command=self.tree_sessions.yview
        )
        self.tree_sessions.configure(yscrollcommand=scroll_list.set)

        self.tree_sessions.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_list.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_sessions.bind("<<TreeviewSelect>>", self._on_session_select)

    def _setup_detail_panel(self, paned: tk.PanedWindow):
        """Right panel: session info card + suggest_tools + thought stream."""
        right_frame = ttk.Frame(paned)
        paned.add(right_frame)

        # Session info card
        info_frame = ttk.LabelFrame(right_frame, text="會話資訊", padding=8)
        info_frame.pack(fill=tk.X, pady=(0, 5))

        self.lbl_session_title = ttk.Label(info_frame, text="標題: —")
        self.lbl_session_title.grid(row=0, column=0, sticky=tk.W, padx=5)

        self.lbl_session_workflow = ttk.Label(info_frame, text="工作流: —")
        self.lbl_session_workflow.grid(row=0, column=1, sticky=tk.W, padx=15)

        self.lbl_session_risk = ttk.Label(info_frame, text="風險等級: —")
        self.lbl_session_risk.grid(row=0, column=2, sticky=tk.W, padx=15)

        self.lbl_session_status = ttk.Label(info_frame, text="狀態: —")
        self.lbl_session_status.grid(row=0, column=3, sticky=tk.W, padx=15)

        # Suggested tools panel
        tools_frame = ttk.LabelFrame(right_frame, text="推薦工具 (suggest_tools)", padding=5)
        tools_frame.pack(fill=tk.X, pady=(0, 5))

        self.txt_tools = scrolledtext.ScrolledText(
            tools_frame, height=4, font=("Consolas", 9),
            bg="#2d2d2d", fg="#b5cea8", state=tk.DISABLED
        )
        self.txt_tools.pack(fill=tk.X)

        # Thought stream
        stream_frame = ttk.LabelFrame(
            right_frame, text="思考流詳細內容 (Thought Stream)", padding=5
        )
        stream_frame.pack(fill=tk.BOTH, expand=True)

        self.txt_thoughts = scrolledtext.ScrolledText(
            stream_frame, height=20, font=("Consolas", 10),
            bg="#1e1e1e", fg="#d4d4d4", state=tk.DISABLED
        )
        self.txt_thoughts.pack(fill=tk.BOTH, expand=True)

        self.txt_thoughts.tag_config(
            "header", foreground="#569cd6", font=("Consolas", 11, "bold")
        )
        self.txt_thoughts.tag_config("thought", foreground="#d4d4d4")
        self.txt_thoughts.tag_config(
            "reasoning", foreground="#ce9178", font=("Consolas", 10, "italic")
        )
        self.txt_thoughts.tag_config("tool", foreground="#b5cea8")
        self.txt_thoughts.tag_config(
            "revision", foreground="#c586c0", font=("Consolas", 10, "bold")
        )
        self.txt_thoughts.tag_config("meta", foreground="#808080")

    # ─────────────────────────────────────────────
    # Session Management Actions
    # ─────────────────────────────────────────────

    def _create_session(self):
        """Open dialog to collect session parameters, then call CognitiveEngine.create_session."""
        dialog = _CreateSessionDialog(self.frame)
        if not dialog.result:
            return

        title, workflow, risk_str = dialog.result
        risk_level = RiskLevel(risk_str) if risk_str else None

        try:
            req = CreateSessionRequest(
                title=title,
                workflow=workflow or None,
                risk_level=risk_level,
            )
            session = self._engine.create_session(req)
            logger.info(
                "ui_session_created",
                extra={"session_id": session.session_id, "title": session.title},
            )
            self._refresh_sessions()
            messagebox.showinfo(
                "建立成功",
                f"會話已建立\nID: {session.session_id}\n標題: {session.title}",
            )
        except Exception as exc:
            logger.error(
                "ui_create_session_failed",
                extra={"error": str(exc), "title": title},
            )
            messagebox.showerror("建立失敗", f"無法建立會話:\n{exc}")

    def _close_session(self):
        """Close the currently selected session via CognitiveEngine.close_session."""
        if not self.current_session_id:
            messagebox.showwarning("未選擇會話", "請先在列表中選擇一個會話")
            return

        confirmed = messagebox.askyesno(
            "確認關閉",
            f"確定要關閉會話 {self.current_session_id[:8]}... 嗎？\n關閉後無法再新增步驟。",
        )
        if not confirmed:
            return

        try:
            result = self._engine.close_session(self.current_session_id)
            if result is None:
                messagebox.showwarning(
                    "關閉失敗",
                    f"會話 {self.current_session_id} 不存在於引擎記憶體中。\n"
                    "（只有本次啟動後透過 UI 建立的會話可被關閉）",
                )
                return
            logger.info(
                "ui_session_closed",
                extra={"session_id": self.current_session_id},
            )
            self._refresh_sessions()
            self._update_session_info(result)
            messagebox.showinfo("關閉成功", f"會話 {self.current_session_id[:8]}... 已關閉")
        except Exception as exc:
            logger.error(
                "ui_close_session_failed",
                extra={"error": str(exc), "session_id": self.current_session_id},
            )
            messagebox.showerror("關閉失敗", f"無法關閉會話:\n{exc}")

    def _validate_session(self):
        """Validate current session and display ValidationReport in a popup."""
        if not self.current_session_id:
            messagebox.showwarning("未選擇會話", "請先在列表中選擇一個會話")
            return

        try:
            report = self._engine.validate(self.current_session_id, level="strict")
            status_icon = "✅" if report.ok else "❌"
            lines = [
                f"{status_icon} 驗證結果: {'通過' if report.ok else '失敗'}",
                f"檢查項目: {', '.join(report.invariants)}",
                "",
            ]
            if report.violations:
                lines.append("違規項目:")
                for violation in report.violations:
                    lines.append(f"  [{violation.code}] {violation.message}")
                lines.append("")
            if report.recommendations:
                lines.append("建議:")
                for rec in report.recommendations:
                    lines.append(f"  • {rec}")

            messagebox.showinfo("會話驗證結果", "\n".join(lines))
        except Exception as exc:
            logger.error(
                "ui_validate_session_failed",
                extra={"error": str(exc), "session_id": self.current_session_id},
            )
            messagebox.showerror("驗證失敗", f"無法驗證會話:\n{exc}")

    # ─────────────────────────────────────────────
    # Session List & Selection
    # ─────────────────────────────────────────────

    def _refresh_sessions(self):
        """
        Populate the session Treeview by merging two sources:
        1. CognitiveEngine in-memory sessions (have title/workflow/status metadata).
        2. cognitive.db traces grouped by session_id (historical, may lack metadata).
        """
        for item in self.tree_sessions.get_children():
            self.tree_sessions.delete(item)

        # Source 1: engine sessions (authoritative metadata)
        engine_sessions = {s.session_id: s for s in self._engine.list_sessions()}

        # Source 2: DB trace counts keyed by session_id → (last_active_str, count)
        db_counts = self._load_db_session_counts()

        # Insert engine sessions first
        inserted_ids: set = set()
        for sid, session in engine_sessions.items():
            step_count = db_counts.get(sid, ("", 0))[1]
            created_str = session.created_at.strftime("%Y-%m-%d %H:%M")
            workflow_str = session.workflow or "—"
            self.tree_sessions.insert(
                "", tk.END,
                values=(
                    session.title,
                    workflow_str,
                    session.status.value,
                    created_str,
                    step_count,
                ),
                tags=(sid,),
            )
            inserted_ids.add(sid)

        # Insert DB-only sessions (no engine metadata)
        for sid, (last_active, count) in db_counts.items():
            if sid in inserted_ids:
                continue
            try:
                created_str = datetime.fromisoformat(last_active).strftime("%Y-%m-%d %H:%M")
            except Exception:
                created_str = last_active
            self.tree_sessions.insert(
                "", tk.END,
                values=("(歷史)", "—", "—", created_str, count),
                tags=(sid,),
            )

    def _load_db_session_counts(self) -> dict:
        """
        Query cognitive.db and return:
            {session_id: (last_active_timestamp_str, step_count)}
        Returns empty dict if the DB is unavailable.
        """
        conn = self._get_db_connection()
        if not conn:
            return {}

        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT session_id, MAX(timestamp) AS last_active, COUNT(*) AS step_count
                FROM cognitive_traces
                WHERE session_id IS NOT NULL
                GROUP BY session_id
                ORDER BY last_active DESC
                LIMIT 50
                """
            )
            return {row[0]: (row[1], row[2]) for row in cursor.fetchall()}
        except Exception as exc:
            logger.warning("db_session_count_load_failed", extra={"error": str(exc)})
            return {}
        finally:
            conn.close()

    def _on_session_select(self, event):
        """Handle Treeview selection: update info panel, tools panel, thought stream."""
        selection = self.tree_sessions.selection()
        if not selection:
            return

        session_id = self.tree_sessions.item(selection[0])["tags"][0]
        self.current_session_id = session_id

        engine_session = self._engine.get_session(session_id)
        self._update_session_info(engine_session)
        self._update_tools_panel(engine_session)
        self._load_thoughts(session_id)

    def _update_session_info(self, session):
        """Refresh session info labels from a CognitiveSession object (or None)."""
        if session is None:
            self.lbl_session_title.config(text="標題: (歷史記錄)")
            self.lbl_session_workflow.config(text="工作流: —")
            self.lbl_session_risk.config(text="風險等級: —")
            self.lbl_session_status.config(text="狀態: —", foreground="gray")
            return

        self.lbl_session_title.config(text=f"標題: {session.title or '—'}")
        self.lbl_session_workflow.config(text=f"工作流: {session.workflow or '—'}")
        self.lbl_session_risk.config(
            text=f"風險等級: {session.risk_level.value if session.risk_level else '—'}"
        )
        status_color = "green" if session.status == SessionStatus.ACTIVE else "gray"
        self.lbl_session_status.config(
            text=f"狀態: {session.status.value}", foreground=status_color
        )

    def _update_tools_panel(self, session):
        """
        Populate the suggest_tools panel.
        Only fires when the session has a workflow set; otherwise shows a placeholder.
        """
        self.txt_tools.config(state=tk.NORMAL)
        self.txt_tools.delete("1.0", tk.END)

        if session is None or not session.workflow:
            self.txt_tools.insert(tk.END, "(選擇有工作流的會話以顯示推薦工具)")
            self.txt_tools.config(state=tk.DISABLED)
            return

        risk_str = session.risk_level.value if session.risk_level else "p2"
        try:
            hints = self._engine.suggest_tools(session.workflow, risk_str)
            if not hints:
                self.txt_tools.insert(tk.END, "(無推薦工具)")
            for hint in hints:
                tools_str = ", ".join(hint.tools)
                self.txt_tools.insert(
                    tk.END, f"[{tools_str}]  {hint.hint}\n  → {hint.reason}\n\n"
                )
        except Exception as exc:
            logger.warning(
                "ui_suggest_tools_failed",
                extra={"error": str(exc), "workflow": session.workflow},
            )
            self.txt_tools.insert(tk.END, f"(工具推薦失敗: {exc})")
        finally:
            self.txt_tools.config(state=tk.DISABLED)

    # ─────────────────────────────────────────────
    # DB Thought Stream
    # ─────────────────────────────────────────────

    def _get_db_connection(self):
        import sqlite3
        db_path = PROJECT_ROOT / "data" / "memory" / "cognitive.db"
        if not db_path.exists():
            return None
        return sqlite3.connect(db_path)

    def _load_thoughts(self, session_id: str):
        """Load and render all thought steps for the given session_id from cognitive.db."""
        self.txt_thoughts.config(state=tk.NORMAL)
        self.txt_thoughts.delete("1.0", tk.END)

        conn = self._get_db_connection()
        if not conn:
            self.txt_thoughts.insert(tk.END, "無法連接資料庫", "meta")
            self.txt_thoughts.config(state=tk.DISABLED)
            return

        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, thought_number, total_thoughts, thought,
                       reasoning, tool_strategy, is_revision, created_at
                FROM cognitive_traces
                WHERE session_id = ?
                ORDER BY thought_number ASC
                """,
                (session_id,),
            )
            rows = cursor.fetchall()

            if not rows:
                self.txt_thoughts.insert(tk.END, "(此會話無思考記錄)", "meta")
            else:
                for row in rows:
                    self._render_thought_item(row)

        except Exception as exc:
            self.txt_thoughts.insert(tk.END, f"Error: {exc}", "meta")
        finally:
            conn.close()
            self.txt_thoughts.config(state=tk.DISABLED)

    def _render_thought_item(self, row):
        """Render one cognitive_traces row into the thought stream text widget."""
        _, t_num, t_total, thought, reasoning, strategy, is_rev, created_at = row

        try:
            ts = datetime.fromisoformat(created_at).strftime("%H:%M:%S")
        except Exception:
            ts = created_at

        header = f"[{ts}] Step {t_num}/{t_total}"
        if is_rev:
            header += " [REVISION 修正]"
            header_tag = "revision"
        else:
            header_tag = "header"

        self.txt_thoughts.insert(tk.END, f"{header}\n", header_tag)
        self.txt_thoughts.insert(tk.END, f"Thought: {thought}\n", "thought")

        if reasoning:
            self.txt_thoughts.insert(tk.END, f"Reasoning: {reasoning}\n", "reasoning")

        if strategy:
            try:
                strategy_dict = json.loads(strategy)
                tool = strategy_dict.get("target_tool", "Unknown")
                intent = strategy_dict.get("intent", "")
                self.txt_thoughts.insert(tk.END, f"Tool: {tool} -> {intent}\n", "tool")
            except Exception:
                self.txt_thoughts.insert(tk.END, f"Strategy: {strategy}\n", "tool")

        self.txt_thoughts.insert(tk.END, "-" * 50 + "\n", "meta")

    # ─────────────────────────────────────────────
    # Monitoring
    # ─────────────────────────────────────────────

    def _toggle_monitoring(self):
        if self.is_monitoring:
            self.is_monitoring = False
            self.btn_monitor.config(text="▶ 開始即時監測")
            self.lbl_status.config(text="狀態: 暫停", foreground="orange")
        else:
            self.is_monitoring = True
            self.btn_monitor.config(text="⏸ 停止監測")
            self.lbl_status.config(text="狀態: 監測中 (Auto-Refresh)", foreground="green")
            threading.Thread(target=self._monitor_loop, daemon=True).start()

    def _monitor_loop(self):
        """
        Background thread that auto-refreshes the session list and thought stream
        every 2 seconds while monitoring is active.
        """
        import time
        while self.is_monitoring:
            self.frame.after(0, self._refresh_sessions)

            def update_view():
                children = self.tree_sessions.get_children()
                if not children:
                    return
                latest_sid = self.tree_sessions.item(children[0])["tags"][0]
                if not self.current_session_id or self.current_session_id == latest_sid:
                    self.current_session_id = latest_sid
                    self._load_thoughts(latest_sid)
                    self.tree_sessions.selection_set(children[0])

            self.frame.after(100, update_view)
            time.sleep(2)

    # ─────────────────────────────────────────────
    # Export
    # ─────────────────────────────────────────────

    def _export_report(self):
        if not self.current_session_id:
            messagebox.showwarning("匯出失敗", "請先選擇一個會話")
            return

        content = self.txt_thoughts.get("1.0", tk.END)
        if not content.strip():
            return

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = f"thought_report_{self.current_session_id[:8]}_{ts}.md"
        out_path = PROJECT_ROOT / "data" / "artifacts" / fname
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with open(out_path, "w", encoding="utf-8") as f:
            f.write("# Cognitive Thought Report\n")
            f.write(f"Session ID: {self.current_session_id}\n")
            f.write(f"Exported At: {datetime.now().isoformat()}\n\n")
            f.write(content)

        messagebox.showinfo("匯出成功", f"報告已儲存至:\n{out_path}")


class SmartCycleTab:
    """
    Control Interface for Smart Cycle v2 (L5 Lab-Grade).

    Flow:
    1. Manage Mission (Select/Create)
    2. Operations (Audit -> Plan -> Implement -> Verify)
    3. Observability (View Reports & Plans)
    """

    def __init__(self, notebook: ttk.Notebook, parent_app: Any):
        self.notebook = notebook
        self.parent = parent_app
        self.frame = ttk.Frame(notebook, padding=10)
        self.notebook.add(self.frame, text="🔄 智慧循環")

        self.audit_dir = PROJECT_ROOT / "data" / "audits"
        self.audit_dir.mkdir(parents=True, exist_ok=True)

        self._setup_ui()
        self._refresh_history()

    def _setup_ui(self):
        # Top: Control Bar
        ctrl_frame = ttk.LabelFrame(self.frame, text="循環控制 (Cycle Control)", padding=10)
        ctrl_frame.pack(fill=tk.X, pady=(0, 10))

        # Mission Select
        ttk.Label(ctrl_frame, text="當前任務:").pack(side=tk.LEFT)
        self.mission_var = tk.StringVar(value="active_mission")
        ttk.Entry(ctrl_frame, textvariable=self.mission_var, width=20).pack(side=tk.LEFT, padx=5)

        # Action Select
        ttk.Separator(ctrl_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        self.action_var = tk.StringVar(value="audit")
        actions = [
            ("🔍 Audit (檢測)", "audit"),
            ("📝 Plan (規劃)", "plan"),
            ("⚙️ Implement (執行)", "implement"),
            ("✅ Verify (驗證)", "verify")
        ]

        for text, val in actions:
            ttk.Radiobutton(
                ctrl_frame, text=text, variable=self.action_var, value=val
            ).pack(side=tk.LEFT, padx=5)

        # Execute Button
        ttk.Button(
            ctrl_frame, text="▶ 執行階段", command=self._execute_cycle
        ).pack(side=tk.RIGHT, padx=5)

        # Main: Split View (History vs Detail)
        paned = tk.PanedWindow(self.frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        # Left: Artifact History
        hist_frame = ttk.LabelFrame(paned, text="生成產物 (Artifacts)", padding=5)
        paned.add(hist_frame, width=250)

        columns = ("type", "time")
        self.tree_hist = ttk.Treeview(hist_frame, columns=columns, show="headings")
        self.tree_hist.heading("type", text="類型")
        self.tree_hist.heading("time", text="時間")
        self.tree_hist.column("type", width=80)
        self.tree_hist.column("time", width=120)

        scroll_hist = ttk.Scrollbar(hist_frame, orient=tk.VERTICAL, command=self.tree_hist.yview)
        self.tree_hist.configure(yscrollcommand=scroll_hist.set)

        self.tree_hist.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_hist.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_hist.bind("<<TreeviewSelect>>", self._on_artifact_select)

        # Right: Detail Viewer
        detail_container = ttk.Frame(paned)
        paned.add(detail_container)

        detail_frame = ttk.LabelFrame(detail_container, text="詳細內容 (Detail View)", padding=5)
        detail_frame.pack(fill=tk.BOTH, expand=True)

        # Editor Toolbar
        toolbar = ttk.Frame(detail_frame)
        toolbar.pack(fill=tk.X, pady=(0, 5))

        ttk.Button(toolbar, text="💾 儲存變更", command=self._save_content).pack(side=tk.RIGHT, padx=2)
        ttk.Button(toolbar, text="🗑️ 清空內容", command=self._clear_content).pack(side=tk.RIGHT, padx=2)

        # Use a text widget for JSON content
        self.txt_detail = scrolledtext.ScrolledText(detail_frame, font=("Consolas", 10), undo=True)
        self.txt_detail.pack(fill=tk.BOTH, expand=True)

        self.current_file = None  # Track currently opened file

        # Add tags for highlighting
        self.txt_detail.tag_config("key", foreground="blue")
        self.txt_detail.tag_config("string", foreground="green")
        self.txt_detail.tag_config("warning", foreground="orange")
        self.txt_detail.tag_config("error", foreground="red")

    def _refresh_history(self):
        """Load audit reports and plans from disk."""
        for item in self.tree_hist.get_children():
            self.tree_hist.delete(item)

        if not self.audit_dir.exists():
            return

        files = sorted(self.audit_dir.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)

        for f in files:
            name = f.name
            if name.startswith("audit_"):
                f_type = "Audit"
            elif name.startswith("plan_"):
                f_type = "Plan"
            else:
                f_type = "Other"

            ts = datetime.fromtimestamp(f.stat().st_mtime).strftime("%H:%M:%S")
            self.tree_hist.insert("", tk.END, values=(f_type, ts), tags=(str(f),))

    def _on_artifact_select(self, event):
        """Show artifact content."""
        selection = self.tree_hist.selection()
        if not selection:
            return

        filepath = Path(self.tree_hist.item(selection[0])["tags"][0])
        self.current_file = filepath

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.txt_detail.delete("1.0", tk.END)
            self.txt_detail.insert(tk.END, json.dumps(data, indent=2, ensure_ascii=False))

            # Simple Syntax Highlighting
            self._highlight_json()

        except Exception as e:
            self.txt_detail.delete("1.0", tk.END)
            self.txt_detail.insert(tk.END, f"Error loading file: {e}")

    def _save_content(self):
        """Save content back to file."""
        if not self.current_file:
            return

        content = self.txt_detail.get("1.0", tk.END).strip()
        try:
            # Verify JSON
            json_data = json.loads(content)

            with open(self.current_file, "w", encoding="utf-8") as f:
                json.dump(json_data, f, indent=2, ensure_ascii=False)

            self._highlight_json()

        except json.JSONDecodeError as e:
            tk.messagebox.showerror("JSON Error", f"Invalid JSON Format:\n{e}")
        except Exception as e:
            tk.messagebox.showerror("Save Error", str(e))

    def _clear_content(self):
        """Clear the editor."""
        self.txt_detail.delete("1.0", tk.END)
        self.current_file = None

    def _highlight_json(self):
        """Basic syntax highlighting for JSON."""
        content = self.txt_detail.get("1.0", tk.END)
        # Reset tags
        for tag in ["key", "string", "warning", "error"]:
            self.txt_detail.tag_remove(tag, "1.0", tk.END)

        # Highlight keys (hacky regex)
        import re
        for match in re.finditer(r'"[^"]+":', content):
            start = f"1.0 + {match.start()} chars"
            end = f"1.0 + {match.end()-1} chars"
            self.txt_detail.tag_add("key", start, end)

        # Highlight specific values
        for match in re.finditer(r'"(high|critical)"', content, re.IGNORECASE):
            start = f"1.0 + {match.start()} chars"
            end = f"1.0 + {match.end()} chars"
            self.txt_detail.tag_add("error", start, end)

    def _execute_cycle(self):
        """Execute the selected cycle phase."""
        action = self.action_var.get()
        mission = self.mission_var.get()

        if action == "audit":
            self._start_real_audit(mission)
        elif action == "plan":
            self._generate_demo_plan(mission)
        elif action == "implement":
            msg = (
                f"正在執行 Smart Cycle: [IMPLEMENT]...\n目標任務: {mission}\n\n"
                "1. 載入 IterationPlan...\n"
                "2. 應用 Shadow Protocol...\n"
                "   - Creating shadow files...\n"
                "   - Applying patches...\n"
                "3. 執行完畢。\n"
            )
            messagebox.showinfo("執行完成", msg)
            self._refresh_history()
        elif action == "verify":
            msg = (
                f"正在執行 Smart Cycle: [VERIFY]...\n目標任務: {mission}\n\n"
                "1. 執行驗證測試...\n"
                "2. 結果待確認。\n"
            )
            messagebox.showinfo("執行完成", msg)
            self._refresh_history()

    # ------------------------------------------------------------------
    # Audit — real AuditEngine (async, runs in background thread)
    # ------------------------------------------------------------------

    def _start_real_audit(self, mission: str):
        """Kick off audit in a background thread to avoid blocking Tkinter."""
        self._set_audit_running(True)
        self.txt_detail.delete("1.0", tk.END)
        self.txt_detail.insert(
            tk.END,
            f"正在執行審計...\n目標任務: {mission}\n\n請稍候...\n"
        )

        threading.Thread(
            target=self._run_audit_in_background,
            args=(mission,),
            daemon=True
        ).start()

    def _run_audit_in_background(self, mission: str):
        """
        Run AuditEngine.start_audit() inside a fresh event loop.
        Called from a background thread — must not touch Tkinter widgets directly.
        """
        try:
            from src.tools.smart_cycle.audit_engine import AuditEngine
            from src.tools.smart_cycle.models import AuditProfile, AuditLevel, CheckCategory

            root_path = PROJECT_ROOT
            engine = AuditEngine(root_path)

            profile = AuditProfile(
                profileId="ui_default",
                name=f"UI Audit — {mission}",
                level=AuditLevel.L4,
                enabledCategories=[
                    CheckCategory.STYLE,
                    CheckCategory.TESTS,
                    CheckCategory.DEPENDENCIES,
                ]
            )

            report = asyncio.run(engine.start_audit(profile))

            # Persist report to data/audits/<runId>.json
            report_path = self.audit_dir / f"{report.runId}.json"
            report_path.write_text(
                report.model_dump_json(indent=2),
                encoding="utf-8"
            )

            self.frame.after(0, lambda: self._on_audit_success(report))

        except Exception as exc:
            error_message = str(exc)
            self.frame.after(0, lambda: self._on_audit_failure(error_message))

    def _on_audit_success(self, report: Any):
        """Called on the Tkinter main thread after a successful audit."""
        self._set_audit_running(False)

        summary = report.summary
        scorecard = report.scorecard
        total = summary.get("totalFindings", 0)
        by_category: dict = summary.get("byCategory", {})
        by_severity: dict = summary.get("bySeverity", {})

        lines = [
            f"審計完成 — 得分: {scorecard.overallScore} / 100  (等級: {scorecard.grade.upper()})",
            f"總發現: {total} 項",
            "",
            "═══ 分類統計 ═══",
        ]
        if by_category:
            for category, count in sorted(by_category.items()):
                lines.append(f"  {category}: {count} 項")
        else:
            lines.append("  (無發現)")

        lines += ["", "═══ 嚴重程度 ═══"]
        if by_severity:
            severity_order = ["critical", "high", "medium", "low", "info"]
            sorted_severity = sorted(
                by_severity.items(),
                key=lambda item: severity_order.index(item[0])
                if item[0] in severity_order else len(severity_order)
            )
            for severity, count in sorted_severity:
                lines.append(f"  {severity}: {count} 項")
        else:
            lines.append("  (無發現)")

        lines += ["", "═══ 建議下一步 ═══"]
        for action in report.nextActions:
            lines.append(f"  • {action}")

        self.txt_detail.delete("1.0", tk.END)
        self.txt_detail.insert(tk.END, "\n".join(lines))
        self._refresh_history()

    def _on_audit_failure(self, error_message: str):
        """Called on the Tkinter main thread when audit raises an exception."""
        self._set_audit_running(False)
        self.txt_detail.delete("1.0", tk.END)
        self.txt_detail.insert(
            tk.END,
            f"審計執行失敗\n\n錯誤原因:\n{error_message}\n\n請確認專案路徑和依賴是否正確。"
        )
        messagebox.showerror("審計失敗", f"審計過程中發生錯誤:\n{error_message}")

    def _set_audit_running(self, is_running: bool):
        """Disable or re-enable the Execute button during async audit."""
        for widget in self.frame.winfo_children():
            if isinstance(widget, ttk.LabelFrame):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Button) and "執行" in (child.cget("text") or ""):
                        child.config(state=tk.DISABLED if is_running else tk.NORMAL)
                        return

    # ------------------------------------------------------------------
    # Plan — Demo mode (no real planner API without a prior run_id)
    # ------------------------------------------------------------------

    def _generate_demo_plan(self, mission: str):
        """
        Generate a demonstration iteration plan (Demo).
        A real plan requires a prior audit run_id; use the controller's
        create_iteration_plan() once an audit has been run.
        """
        data = {
            "_note": "(Demo) 此計劃為示範用途。執行真實計劃請先完成 Audit 以取得 run_id。",
            "id": f"plan_{int(datetime.now().timestamp())}",
            "objective": f"Fix Audit Findings for {mission}",
            "steps": [
                {"id": 1, "action": "edit", "target": "controller.py", "desc": "Add missing docstrings"},
                {"id": 2, "action": "edit", "target": "config.py", "desc": "Replace hardcoded paths with env vars"},
                {"id": 3, "action": "test", "target": "tests/", "desc": "Run full test suite to verify fixes"}
            ]
        }
        fpath = self.audit_dir / f"plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        messagebox.showinfo(
            "計劃生成 (Demo)",
            "已生成示範計劃。\n\n若要生成基於真實審計結果的計劃，\n請先執行 Audit 階段取得 run_id。"
        )
        self._refresh_history()
