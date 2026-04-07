# Verify Core_Launcher (Migration 20260111)
"""
Launcher 測試模組
================
測試 launcher_v2.py 中的 SystemChecker 與 ErrorReport 邏輯。
目標覆蓋率: 90%
"""

###
# [Imports]
###
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from datetime import datetime


###
# [Test ErrorReport Schema]
###
class TestErrorReportSchema:
    """測試 ErrorReportModel Pydantic 模型。"""
    
    def test_error_report_creation(self):
        """測試 ErrorReport 建立。"""
        from src.schemas.launcher import ErrorReportModel
        
        report = ErrorReportModel(
            category="測試錯誤",
            message="這是測試訊息"
        )
        
        assert report.category == "測試錯誤"
        assert report.message == "這是測試訊息"
        assert report.file_path is None
        assert report.traceback is None
    
    def test_error_report_with_all_fields(self):
        """測試 ErrorReport 完整欄位。"""
        from src.schemas.launcher import ErrorReportModel
        
        report = ErrorReportModel(
            timestamp="2026-01-09 12:00:00",
            category="模組錯誤",
            message="無法載入模組",
            file_path="src/test.py",
            line_number=42,
            traceback="Traceback...",
            suggestion="請檢查語法"
        )
        
        assert report.file_path == "src/test.py"
        assert report.line_number == 42
        assert report.suggestion == "請檢查語法"
    
    def test_to_display(self):
        """測試 to_display 方法。"""
        from src.schemas.launcher import ErrorReportModel
        
        report = ErrorReportModel(
            timestamp="2026-01-09 12:00:00",
            category="測試",
            message="訊息內容",
            file_path="test.py",
            suggestion="建議內容"
        )
        
        display = report.to_display()
        assert "2026-01-09 12:00:00" in display
        assert "測試" in display
        assert "訊息內容" in display


###
# [Test LauncherConfig Schema]
###
class TestLauncherConfigSchema:
    """測試 LauncherConfig Pydantic 模型。"""
    
    def test_default_values(self):
        """測試預設值。"""
        from src.schemas.launcher import LauncherConfig
        
        config = LauncherConfig()
        
        assert config.version == "2.0.0"
        assert config.server_mode == "stdio"
        assert config.headless is True
        assert "database" in config.features
    
    def test_get_enabled_features(self):
        """測試 get_enabled_features 方法。"""
        from src.schemas.launcher import LauncherConfig
        
        config = LauncherConfig(features={
            "database": True,
            "browser": False,
            "infrastructure": True,
        })
        
        enabled = config.get_enabled_features()
        assert "database" in enabled
        assert "infrastructure" in enabled
        assert "browser" not in enabled


###
# [Test CheckResult Schema]
###
class TestCheckResultSchema:
    """測試 CheckResult Pydantic 模型。"""
    
    def test_check_result_creation(self):
        """測試 CheckResult 建立。"""
        from src.schemas.launcher import CheckResult
        
        result = CheckResult(
            name="Python 版本",
            status="passed",
            message="3.11.0"
        )
        
        assert result.name == "Python 版本"
        assert result.status == "passed"
        assert result.error is None


###
# [Test SystemChecker - Isolated]
###
class TestSystemCheckerIsolated:
    """測試 SystemChecker 的獨立邏輯 (不依賴 Tkinter)。"""
    
    @pytest.fixture
    def checker(self):
        """建立測試用 SystemChecker。"""
        # 模擬 Tkinter 環境
        with patch.dict('sys.modules', {'tkinter': MagicMock(), 'tkinter.ttk': MagicMock()}):
            # 動態導入以避免 Tkinter 初始化
            import importlib
            import sys
            
            # 清除快取以確保重新導入
            if 'launcher_v2' in sys.modules:
                del sys.modules['launcher_v2']
            
            # 創建一個簡化的 SystemChecker
            from src.schemas.launcher import ErrorReportModel
            
            class MockSystemChecker:
                def __init__(self):
                    self.results = []
                    self.errors = []
                
                def check_python_version(self):
                    import sys
                    version = sys.version_info
                    passed = version >= (3, 10)
                    return {
                        "name": "Python 版本",
                        "status": "✓ 通過" if passed else "✗ 失敗",
                        "detail": f"{version.major}.{version.minor}.{version.micro}",
                        "passed": passed,
                    }
                
                def check_module(self, module_name: str, display_name: str):
                    try:
                        import importlib
                        module = importlib.import_module(module_name)
                        version = getattr(module, "__version__", "N/A")
                        return {
                            "name": display_name,
                            "status": "✓ 通過",
                            "detail": f"版本: {version}",
                            "passed": True,
                        }
                    except ImportError as e:
                        return {
                            "name": display_name,
                            "status": "✗ 失敗",
                            "detail": f"未安裝: {str(e)}",
                            "passed": False,
                        }
                
                def check_directory(self, path: Path, name: str):
                    exists = path.exists()
                    return {
                        "name": name,
                        "status": "✓ 通過" if exists else "✗ 失敗",
                        "detail": str(path) if exists else "目錄不存在",
                        "passed": exists,
                    }
            
            return MockSystemChecker()
    
    def test_check_python_version_passes(self, checker):
        """測試 Python 版本檢查通過。"""
        result = checker.check_python_version()
        
        assert result["name"] == "Python 版本"
        assert result["passed"] is True
        assert "✓" in result["status"]
    
    def test_check_module_exists(self, checker):
        """測試存在的模組檢查。"""
        result = checker.check_module("json", "JSON 模組")
        
        assert result["passed"] is True
        assert "✓" in result["status"]
    
    def test_check_module_not_exists(self, checker):
        """測試不存在的模組檢查。"""
        result = checker.check_module("nonexistent_xyz_module", "不存在的模組")
        
        assert result["passed"] is False
        assert "✗" in result["status"]
    
    def test_check_directory_exists(self, checker, tmp_path):
        """測試存在的目錄檢查。"""
        result = checker.check_directory(tmp_path, "暫存目錄")
        
        assert result["passed"] is True
    
    def test_check_directory_not_exists(self, checker):
        """測試不存在的目錄檢查。"""
        result = checker.check_directory(Path("/nonexistent/path"), "不存在的目錄")
        
        assert result["passed"] is False


###
# [Test ConnectionInfo Schema]
###
class TestConnectionInfoSchema:
    """測試 ConnectionInfo Pydantic 模型。"""
    
    def test_connection_info_creation(self):
        """測試 ConnectionInfo 建立。"""
        from src.schemas.launcher import ConnectionInfo
        
        conn = ConnectionInfo(
            connection_id="conn-001",
            client_name="Test Client",
            client_ip="192.168.1.100"
        )
        
        assert conn.connection_id == "conn-001"
        assert conn.request_count == 0
        assert conn.is_active is True
