"""
Tests for src/core/debug.py — DebugEngine
==========================================
驗證 apply_fix()、_read_code_context()、analyze_traceback() 的核心邏輯。

策略：
- 以 tmp_path fixture 建立真實的臨時檔案，避免 Mock I/O。
- DebugEngine._root 透過 monkeypatch 指向 tmp_path，使路徑安全檢查
  在測試沙箱內正常運作。
- get_config() 以 monkeypatch 替換，隔離對 .env 和真實專案目錄的依賴。
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.core.debug import DebugEngine


# ═══════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════

def _make_engine(root: Path) -> DebugEngine:
    """
    建立 DebugEngine 並將 _root 指向指定目錄，
    不觸及真實的 get_config() 或磁碟上的專案根目錄。
    """
    mock_config = MagicMock()
    mock_config.system.root_path = root

    engine = DebugEngine.__new__(DebugEngine)
    engine.config = mock_config
    engine._root = root
    return engine


def _write_shadow(target_path: Path, fix_id: str, content: str = "fixed content\n") -> Path:
    """
    在 target_path 的同一目錄建立符合命名規則的 shadow file，
    並回傳其路徑。
    """
    shadow_path = target_path.parent / f"{target_path.stem}_fix_{fix_id}{target_path.suffix}"
    shadow_path.write_text(content, encoding="utf-8")
    return shadow_path


# ═══════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════

@pytest.fixture
def root(tmp_path: Path) -> Path:
    """使用 tmp_path 作為專案根目錄沙箱。"""
    return tmp_path


@pytest.fixture
def engine(root: Path) -> DebugEngine:
    return _make_engine(root)


# ═══════════════════════════════════════════
# apply_fix — 正常流程
# ═══════════════════════════════════════════

class TestApplyFixSuccess:

    def test_target_content_is_replaced(self, engine: DebugEngine, root: Path):
        """shadow 內容應完整寫入 target 檔案。"""
        target = root / "module.py"
        target.write_text("original content\n", encoding="utf-8")
        fix_id = "abc12345"
        shadow = _write_shadow(target, fix_id, "fixed content\n")

        shadow_rel = str(shadow.relative_to(root))
        result = engine.apply_fix(fix_id, shadow_rel)

        assert result is True
        assert target.read_text(encoding="utf-8") == "fixed content\n"

    def test_shadow_file_is_removed_after_success(self, engine: DebugEngine, root: Path):
        """合併成功後 shadow 檔案應被刪除。"""
        target = root / "module.py"
        target.write_text("original\n", encoding="utf-8")
        fix_id = "def67890"
        shadow = _write_shadow(target, fix_id)

        engine.apply_fix(fix_id, str(shadow.relative_to(root)))

        assert not shadow.exists()

    def test_no_leftover_tmp_file_after_success(self, engine: DebugEngine, root: Path):
        """成功合併後不應有孤立的 .tmp 檔案殘留。"""
        target = root / "service.py"
        target.write_text("old\n", encoding="utf-8")
        fix_id = "tmp99999"
        shadow = _write_shadow(target, fix_id)

        engine.apply_fix(fix_id, str(shadow.relative_to(root)))

        tmp_files = list(root.glob(f"*.tmp_{fix_id}*"))
        assert tmp_files == []


# ═══════════════════════════════════════════
# apply_fix — 失敗 / 邊界
# ═══════════════════════════════════════════

class TestApplyFixFailure:

    def test_returns_false_when_shadow_does_not_exist(self, engine: DebugEngine, root: Path):
        """shadow 不存在時應回傳 False，不拋出例外。"""
        result = engine.apply_fix("aaa11111", "nonexistent_fix_aaa11111.py")
        assert result is False

    def test_returns_false_when_shadow_is_empty(self, engine: DebugEngine, root: Path):
        """shadow 存在但為空（0 bytes）時應回傳 False。"""
        target = root / "empty_target.py"
        target.write_text("original\n", encoding="utf-8")
        fix_id = "emp00000"
        shadow = root / f"empty_target_fix_{fix_id}.py"
        shadow.write_bytes(b"")

        result = engine.apply_fix(fix_id, str(shadow.relative_to(root)))
        assert result is False

    def test_returns_false_when_target_does_not_exist(self, engine: DebugEngine, root: Path):
        """shadow 存在但對應的 target 不存在時應回傳 False。"""
        fix_id = "bbb22222"
        shadow = root / f"ghost_fix_{fix_id}.py"
        shadow.write_text("content\n", encoding="utf-8")

        result = engine.apply_fix(fix_id, str(shadow.relative_to(root)))
        assert result is False

    def test_returns_false_when_fix_id_not_in_shadow_name(self, engine: DebugEngine, root: Path):
        """shadow 檔名不包含 fix_id marker 時應回傳 False。"""
        target = root / "module.py"
        target.write_text("original\n", encoding="utf-8")
        shadow = root / "module_misnamed.py"
        shadow.write_text("content\n", encoding="utf-8")

        result = engine.apply_fix("ccc33333", str(shadow.relative_to(root)))
        assert result is False

    def test_returns_false_on_path_traversal(self, engine: DebugEngine, root: Path):
        """shadow 路徑嘗試逃逸根目錄時應回傳 False（安全檢查）。"""
        traversal_path = "../../../etc/passwd"
        result = engine.apply_fix("ddd44444", traversal_path)
        assert result is False

    def test_original_file_unchanged_on_failure(self, engine: DebugEngine, root: Path):
        """apply_fix 失敗時，原始 target 內容不應被修改。"""
        target = root / "module.py"
        original_content = "original content\n"
        target.write_text(original_content, encoding="utf-8")

        # shadow 不存在，預期失敗
        result = engine.apply_fix("eee55555", "nonexistent_fix_eee55555.py")

        assert result is False
        assert target.read_text(encoding="utf-8") == original_content


# ═══════════════════════════════════════════
# _read_code_context
# ═══════════════════════════════════════════

class TestReadCodeContext:

    def _make_source_file(self, tmp_path: Path, num_lines: int = 20) -> Path:
        """建立含有 num_lines 行、每行為 'line {N}' 的源碼檔案。"""
        source = tmp_path / "source.py"
        source.write_text(
            "\n".join(f"line {i}" for i in range(1, num_lines + 1)),
            encoding="utf-8",
        )
        return source

    def test_returns_context_string_for_valid_line(self, engine: DebugEngine, tmp_path: Path):
        """指定有效行號時應回傳包含行號的上下文字串。"""
        source = self._make_source_file(tmp_path)
        context = engine._read_code_context(source, error_line=10)
        assert context is not None
        assert "10 |" in context

    def test_context_contains_surrounding_lines(self, engine: DebugEngine, tmp_path: Path):
        """上下文應包含錯誤行前後 5 行的內容。"""
        source = self._make_source_file(tmp_path, num_lines=20)
        # error_line=10：期望行 5-15（前後各 5 行）
        context = engine._read_code_context(source, error_line=10)
        assert context is not None
        for line_no in range(5, 16):
            assert f"{line_no:4d} |" in context

    def test_returns_none_for_nonexistent_file(self, engine: DebugEngine, tmp_path: Path):
        """檔案不存在時應回傳 None，不拋出例外。"""
        nonexistent = tmp_path / "does_not_exist.py"
        result = engine._read_code_context(nonexistent, error_line=1)
        assert result is None

    def test_returns_none_for_empty_file(self, engine: DebugEngine, tmp_path: Path):
        """空檔案（0 行）時應回傳 None。"""
        empty_file = tmp_path / "empty.py"
        empty_file.write_text("", encoding="utf-8")
        result = engine._read_code_context(empty_file, error_line=1)
        assert result is None

    def test_returns_none_when_line_exceeds_file_length(self, engine: DebugEngine, tmp_path: Path):
        """行號超出檔案總行數時應回傳 None。"""
        source = self._make_source_file(tmp_path, num_lines=5)
        result = engine._read_code_context(source, error_line=100)
        assert result is None

    def test_returns_none_for_zero_line_number(self, engine: DebugEngine, tmp_path: Path):
        """行號為 0（無效）時應回傳 None。"""
        source = self._make_source_file(tmp_path)
        result = engine._read_code_context(source, error_line=0)
        assert result is None

    def test_returns_none_for_negative_line_number(self, engine: DebugEngine, tmp_path: Path):
        """負行號（無效）時應回傳 None。"""
        source = self._make_source_file(tmp_path)
        result = engine._read_code_context(source, error_line=-5)
        assert result is None

    def test_context_at_file_start_does_not_go_out_of_bounds(self, engine: DebugEngine, tmp_path: Path):
        """錯誤行在檔頭（第 1 行）時，上下文不應請求負索引。"""
        source = self._make_source_file(tmp_path, num_lines=10)
        context = engine._read_code_context(source, error_line=1)
        assert context is not None
        assert "   1 |" in context

    def test_context_at_file_end_does_not_go_out_of_bounds(self, engine: DebugEngine, tmp_path: Path):
        """錯誤行在檔尾時，上下文不應越界。"""
        source = self._make_source_file(tmp_path, num_lines=10)
        context = engine._read_code_context(source, error_line=10)
        assert context is not None
        assert "  10 |" in context


# ═══════════════════════════════════════════
# analyze_traceback
# ═══════════════════════════════════════════

class TestAnalyzeTraceback:

    SAMPLE_TRACEBACK = (
        'Traceback (most recent call last):\n'
        '  File "/project/src/tools/db.py", line 42, in execute\n'
        '    result = conn.run(query)\n'
        'AttributeError: \'NoneType\' object has no attribute \'run\''
    )

    def test_extracts_error_type(self, engine: DebugEngine):
        """應正確解析 Traceback 最後一行的 error_type。"""
        result = engine.analyze_traceback(self.SAMPLE_TRACEBACK)
        assert result["error_type"] == "AttributeError"

    def test_extracts_error_message(self, engine: DebugEngine):
        """應正確解析錯誤訊息文字。"""
        result = engine.analyze_traceback(self.SAMPLE_TRACEBACK)
        assert "'NoneType' object has no attribute 'run'" in result["message"]

    def test_extracts_location_line_number(self, engine: DebugEngine):
        """應解析出正確的行號。"""
        result = engine.analyze_traceback(self.SAMPLE_TRACEBACK)
        assert len(result["locations"]) >= 1
        assert result["locations"][0]["line"] == 42

    def test_extracts_function_name(self, engine: DebugEngine):
        """應解析出函式名稱。"""
        result = engine.analyze_traceback(self.SAMPLE_TRACEBACK)
        assert result["locations"][0]["function"] == "execute"

    def test_high_confidence_when_locations_found(self, engine: DebugEngine):
        """有解析到位置時，confidence 應 > 0.5。"""
        result = engine.analyze_traceback(self.SAMPLE_TRACEBACK)
        assert result["confidence"] > 0.5

    def test_low_confidence_for_unparseable_text(self, engine: DebugEngine):
        """無法解析任何位置時，confidence 應 <= 0.5。"""
        result = engine.analyze_traceback("something went wrong")
        assert result["confidence"] <= 0.5

    def test_result_has_required_keys(self, engine: DebugEngine):
        """回傳值必須包含所有 AnalysisResult 必要欄位。"""
        result = engine.analyze_traceback(self.SAMPLE_TRACEBACK)
        required_keys = {"error_type", "message", "locations", "root_cause_hypothesis", "confidence"}
        assert required_keys.issubset(result.keys())

    def test_code_context_populated_when_file_exists(self, engine: DebugEngine, root: Path):
        """當 traceback 中的檔案存在時，locations 應包含 code_context。"""
        # 在沙箱根目錄建立 traceback 指向的檔案
        src_dir = root / "src" / "tools"
        src_dir.mkdir(parents=True)
        target_file = src_dir / "db.py"
        target_file.write_text(
            "\n".join(f"line_{i} = True" for i in range(1, 60)),
            encoding="utf-8",
        )

        traceback_text = (
            'Traceback (most recent call last):\n'
            f'  File "{target_file}", line 42, in execute\n'
            '    result = conn.run(query)\n'
            "AttributeError: 'NoneType' object has no attribute 'run'"
        )

        result = engine.analyze_traceback(traceback_text)
        assert len(result["locations"]) >= 1
        assert result["locations"][0]["code_context"] is not None
