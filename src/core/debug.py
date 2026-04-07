"""
Debug Core Engine
=================
提供智慧除錯的核心邏輯，包括錯誤分析、修復方案生成與影子檔案管理。

L5 Standards:
- Return TypedDicts/Pydantic Models
- Safety First (Shadow Protocol)
- Logic Separation from Tools
"""

import os
import re
import uuid
from typing import List, Optional, TypedDict
from pathlib import Path

from src.utils import get_logger
from src.config import get_config

logger = get_logger(__name__)

class ErrorLocation(TypedDict):
    file: str
    line: int
    function: Optional[str]
    code_context: Optional[str]

class AnalysisResult(TypedDict):
    error_type: str
    message: str
    locations: List[ErrorLocation]
    root_cause_hypothesis: str
    confidence: float

class FixProposal(TypedDict):
    id: str
    target_file: str
    shadow_file: str
    description: str
    diff: str

class DebugEngine:
    """智慧除錯引擎核心控制器。"""
    
    def __init__(self):
        self.config = get_config()
        self._root = self.config.system.root_path

    def analyze_traceback(self, error_text: str) -> AnalysisResult:
        """
        分析 Traceback 文字，提取關鍵資訊。
        目前使用 Regex Heuristics，未來可擴充 LLM Adapter。
        """
        lines = error_text.strip().split('\n')
        error_type = "Unknown"
        message = "No message found"
        locations = []
        
        # 1. Extract Error Type & Message (usually last line)
        if lines:
            last_line = lines[-1]
            if ":" in last_line:
                parts = last_line.split(":", 1)
                error_type = parts[0].strip()
                message = parts[1].strip()
            else:
                message = last_line
        
        # 2. Extract Locations (File "...", line N, in func)
        # Regex for standard python traceback
        # File "c:\...\mcp\src\tools\db.py", line 123, in execute
        tb_pattern = re.compile(r'File "(.*?)", line (\d+), in (.*)')
        
        for line in lines:
            match = tb_pattern.search(line)
            if match:
                file_path, line_num, func = match.groups()
                # Normalize path relative to root if possible
                try:
                    abs_path = Path(file_path).resolve()
                    rel_path = str(abs_path.relative_to(self._root))
                except ValueError:
                    rel_path = file_path # Keep original if outside root
                
                locations.append({
                    "file": rel_path,
                    "line": int(line_num),
                    "function": func,
                    "code_context": self._read_code_context(abs_path, int(line_num))
                })
        
        return {
            "error_type": error_type,
            "message": message,
            "locations": locations,
            "root_cause_hypothesis": f"Error {error_type} in {locations[-1]['file'] if locations else 'unknown'} at line {locations[-1]['line'] if locations else '?'}",
            "confidence": 0.8 if locations else 0.1
        }

    def _read_code_context(self, file_path: Path, error_line: int, context_lines: int = 5) -> Optional[str]:
        """
        讀取錯誤行附近的源碼上下文（前後各 context_lines 行）。

        Args:
            file_path: 源碼檔案的絕對路徑。
            error_line: 1-based 錯誤行號。
            context_lines: 錯誤行前後各取幾行，預設 5。

        Returns:
            帶行號的上下文字串；檔案不存在或行號無效時回傳 None。
        """
        try:
            source_lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except (OSError, IOError):
            return None

        total_lines = len(source_lines)
        if total_lines == 0 or error_line < 1 or error_line > total_lines:
            return None

        start_index = max(0, error_line - 1 - context_lines)
        end_index = min(total_lines, error_line + context_lines)

        numbered_lines = [
            f"{line_no:4d} | {source_lines[line_no - 1]}"
            for line_no in range(start_index + 1, end_index + 1)
        ]
        return "\n".join(numbered_lines)

    def create_shadow_fix(self, target_file: str, new_content: str) -> FixProposal:
        """
        為目標檔案建立影子副本並寫入修復內容。
        """
        target_path = (self._root / target_file).resolve()
        
        # Security Check
        try:
             target_path.relative_to(self._root)
        except ValueError:
            raise ValueError(f"Security: Target file {target_file} is outside project root.")
            
        if not target_path.exists():
            raise FileNotFoundError(f"Target file {target_file} not found.")

        # Create Shadow Path: filename_shadow_uuid.py
        stem = target_path.stem
        suffix = target_path.suffix
        fix_id = str(uuid.uuid4())[:8]
        shadow_name = f"{stem}_fix_{fix_id}{suffix}"
        shadow_path = target_path.parent / shadow_name
        
        # Write Shadow File
        try:
            shadow_path.write_text(new_content, encoding="utf-8")
        except Exception as e:
            raise RuntimeError(f"Failed to write shadow file: {e}")
            
        return {
            "id": fix_id,
            "target_file": target_file,
            "shadow_file": str(shadow_path.relative_to(self._root)),
            "description": f"Shadow fix for {target_file}",
            "diff": "Diff generation pending" # Future: generate diff
        }

    def apply_fix(self, fix_id: str, shadow_file: str) -> bool:
        """
        將 Shadow File 原子性地合併到正式檔案（TRC-V-M 的 Merge 步驟）。

        實作策略：
          1. 驗證 shadow_file 存在且有內容。
          2. 根據 shadow_file 路徑推算 target_file 路徑
             （shadow 命名格式：{stem}_fix_{fix_id}{suffix}）。
          3. 先將修復內容寫入臨時檔案，再以 os.replace() 原子覆蓋目標
             （os.replace 在同一檔案系統上保證原子性）。
          4. 驗證目標檔案替換成功（size > 0、可讀取）。
          5. 刪除 shadow file。

        Args:
            fix_id: 修復批次 ID（用於 log 追蹤）。
            shadow_file: Shadow 檔案相對於專案根目錄的路徑。

        Returns:
            True  — 合併成功。
            False — 任何步驟失敗；原始目標檔案不受影響。
        """
        shadow_path = (self._root / shadow_file).resolve()

        # ── 安全檢查：shadow 必須在專案根目錄內 ──────────────────────────
        try:
            shadow_path.relative_to(self._root)
        except ValueError:
            logger.error(
                "apply_fix.security_violation",
                fix_id=fix_id,
                shadow_file=shadow_file,
                reason="shadow file is outside project root",
            )
            return False

        # ── 驗證 shadow 存在且非空 ────────────────────────────────────────
        if not shadow_path.exists():
            logger.error(
                "apply_fix.shadow_not_found",
                fix_id=fix_id,
                shadow_file=shadow_file,
            )
            return False

        shadow_content = shadow_path.read_bytes()
        if len(shadow_content) == 0:
            logger.error(
                "apply_fix.shadow_empty",
                fix_id=fix_id,
                shadow_file=shadow_file,
            )
            return False

        # ── 推算 target 路徑（還原 shadow 命名規則）──────────────────────
        # shadow 格式：{stem}_fix_{fix_id}{suffix}
        stem_with_suffix = shadow_path.stem          # e.g. "db_fix_a1b2c3d4"
        fix_marker = f"_fix_{fix_id}"
        if fix_marker not in stem_with_suffix:
            logger.error(
                "apply_fix.cannot_resolve_target",
                fix_id=fix_id,
                shadow_file=shadow_file,
                reason="shadow filename does not contain expected fix_id marker",
            )
            return False

        original_stem = stem_with_suffix[: stem_with_suffix.index(fix_marker)]
        target_path = shadow_path.parent / f"{original_stem}{shadow_path.suffix}"

        if not target_path.exists():
            logger.error(
                "apply_fix.target_not_found",
                fix_id=fix_id,
                target_file=str(target_path),
            )
            return False

        # ── 原子替換：tmp → target ─────────────────────────────────────────
        tmp_path = target_path.with_suffix(f".tmp_{fix_id}{target_path.suffix}")
        try:
            tmp_path.write_bytes(shadow_content)
            os.replace(str(tmp_path), str(target_path))
        except OSError as exc:
            logger.error(
                "apply_fix.replace_failed",
                fix_id=fix_id,
                target_file=str(target_path),
                error=str(exc),
            )
            # 清理孤立的 tmp 檔案（best-effort，不再次拋出）
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass
            return False

        # ── 驗證替換結果 ──────────────────────────────────────────────────
        try:
            verified_size = target_path.stat().st_size
            if verified_size == 0:
                raise ValueError("target file is empty after replace")
            target_path.read_bytes()  # 確認可讀取
        except (OSError, ValueError) as exc:
            logger.error(
                "apply_fix.verification_failed",
                fix_id=fix_id,
                target_file=str(target_path),
                error=str(exc),
            )
            return False

        # ── 清理 shadow file ──────────────────────────────────────────────
        try:
            shadow_path.unlink()
        except OSError as exc:
            # 清理失敗不影響合併結果，但需記錄
            logger.warning(
                "apply_fix.shadow_cleanup_failed",
                fix_id=fix_id,
                shadow_file=shadow_file,
                error=str(exc),
            )

        logger.info(
            "apply_fix.success",
            fix_id=fix_id,
            target_file=str(target_path.relative_to(self._root)),
            size_bytes=verified_size,
        )
        return True

# Singleton
_engine: Optional[DebugEngine] = None

def get_debug_engine() -> DebugEngine:
    global _engine
    if _engine is None:
        _engine = DebugEngine()
    return _engine
