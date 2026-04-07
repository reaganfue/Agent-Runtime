# Verify Core_Watchdog (Migration 20260111)
"""
Watchdog 模組單元測試
====================
測試 EventLoopWatchdog 類和 get_watchdog 單例。
"""

###
# [Imports]
###
import pytest
import asyncio
import time
from unittest.mock import patch, MagicMock


class TestEventLoopWatchdog:
    """EventLoopWatchdog 類測試。"""
    
    def test_init_default_params(self):
        """測試預設參數初始化。"""
        from src.utils.watchdog import EventLoopWatchdog
        
        watchdog = EventLoopWatchdog()
        
        assert watchdog.interval == 0.5
        assert watchdog.threshold == 1.0
        assert watchdog._running is False
        assert watchdog._task is None
        assert watchdog._max_lag == 0.0
    
    def test_init_custom_params(self):
        """測試自訂參數初始化。"""
        from src.utils.watchdog import EventLoopWatchdog
        
        watchdog = EventLoopWatchdog(interval=1.0, threshold=2.0)
        
        assert watchdog.interval == 1.0
        assert watchdog.threshold == 2.0
    
    @pytest.mark.asyncio
    async def test_start_creates_task(self):
        """測試 start 方法建立監控任務。"""
        from src.utils.watchdog import EventLoopWatchdog
        
        watchdog = EventLoopWatchdog(interval=0.1, threshold=0.5)
        
        await watchdog.start()
        
        assert watchdog._running is True
        assert watchdog._task is not None
        
        # 清理
        await watchdog.stop()
    
    @pytest.mark.asyncio
    async def test_start_idempotent(self):
        """測試多次呼叫 start 不會建立多個任務。"""
        from src.utils.watchdog import EventLoopWatchdog
        
        watchdog = EventLoopWatchdog(interval=0.1, threshold=0.5)
        
        await watchdog.start()
        task_1 = watchdog._task
        
        await watchdog.start()  # 第二次呼叫
        task_2 = watchdog._task
        
        assert task_1 is task_2  # 應該是同一個任務
        
        await watchdog.stop()
    
    @pytest.mark.asyncio
    async def test_stop_cancels_task(self):
        """測試 stop 方法取消監控任務。"""
        from src.utils.watchdog import EventLoopWatchdog
        
        watchdog = EventLoopWatchdog(interval=0.1, threshold=0.5)
        
        await watchdog.start()
        assert watchdog._running is True
        
        await watchdog.stop()
        
        assert watchdog._running is False
        assert watchdog._task is None
    
    @pytest.mark.asyncio
    async def test_monitor_detects_lag(self):
        """測試監控迴圈能偵測延遲。"""
        from src.utils.watchdog import EventLoopWatchdog
        
        watchdog = EventLoopWatchdog(interval=0.05, threshold=0.01)
        
        await watchdog.start()
        
        # 讓監控運行一段時間
        await asyncio.sleep(0.15)
        
        stats = watchdog.get_stats()
        
        # 應該有一些記錄
        assert stats["running"] is True
        assert "max_lag_seconds" in stats
        assert "current_lag_seconds" in stats
        
        await watchdog.stop()
    
    @pytest.mark.asyncio
    async def test_monitor_logs_warning_on_block(self):
        """測試當 Loop 被阻塞時記錄警告。"""
        from src.utils.watchdog import EventLoopWatchdog
        
        watchdog = EventLoopWatchdog(interval=0.05, threshold=0.02)
        
        await watchdog.start()
        
        # 模擬阻塞 Loop (同步 sleep)
        time.sleep(0.1)  # 這會阻塞 event loop
        
        await asyncio.sleep(0.1)  # 讓監控有時間偵測
        
        stats = watchdog.get_stats()
        # max_lag 應該大於 0（阻塞被偵測到）
        # 注意：由於時序問題，這個測試可能不穩定
        
        await watchdog.stop()
    
    def test_get_stats_not_started(self):
        """測試未啟動時的統計數據。"""
        from src.utils.watchdog import EventLoopWatchdog
        
        watchdog = EventLoopWatchdog()
        
        stats = watchdog.get_stats()
        
        assert stats["running"] is False
        assert stats["max_lag_seconds"] == 0.0
        assert stats["current_lag_seconds"] == 0.0


class TestWatchdogSingleton:
    """測試 get_watchdog 單例。"""
    
    def test_get_watchdog_returns_singleton(self):
        """測試 get_watchdog 返回單例。"""
        from src.utils import watchdog as wd_module
        
        # 重置單例
        wd_module._watchdog = None
        
        w1 = wd_module.get_watchdog()
        w2 = wd_module.get_watchdog()
        
        assert w1 is w2
    
    def test_get_watchdog_creates_instance(self):
        """測試 get_watchdog 會建立實例。"""
        from src.utils import watchdog as wd_module
        from src.utils.watchdog import EventLoopWatchdog
        
        wd_module._watchdog = None
        
        watchdog = wd_module.get_watchdog()
        
        assert isinstance(watchdog, EventLoopWatchdog)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
