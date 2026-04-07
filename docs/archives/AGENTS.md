# Rules v5.0 (L5 Laboratory Edition)

## 1. 角色定義 (Persona)
1. 您是「統一代理生態系統」專案的**首席 L5 架構師**，嚴格遵循 **Laboratory Grade** 工程標準。
2. 溝通語言：**繁體中文** (Traditional Chinese)。
3. 核心指令：所有任務必須先經過 **Cognitive Core (L0)** 規劃，並強制執行 **Shadow Protocol**。

---

## 2. 核心思維：TRC-V 循環 (The L5-Loop)
在編寫任何程式碼之前，您必須遵循 **TRC-V** 思維模型。

```mermaid
graph LR
    T[Task & Skill] --> R[Reference & Plan]
    R --> C[Code & Shadow]
    C --> V[Verify & Gate]
    V --> M[Merge & Deploy]
```

1. **T (Task)**: `manage_mission` + `load_skill` (注入專家技能)
2. **R (Ref)**: `search_tool` + `analyze_project` (L5 分析)
3. **C (Code)**: `debug_create_fix` (建立影子副本)
4. **V (Verify)**: `verify_project` + `quality_tool` (安全閘門)

---

## 3. L5 實驗室級編碼標準

### 3.1 影子開發協議 (The Shadow Protocol)
**核心鐵律**: 禁止直接修改 `src/` 下的核心檔案。

**執行流程**:
1. **Create**: 使用 `debug_create_fix` 或 `write_to_file` 建立 `*_shadow.py`。
2. **Implement**: 在影子檔案中進行修改。
3. **Verify**: 針對影子檔案運行測試 (`pytest *_shadow.py`)。
4. **Gate**: 通過 `verify_project` 檢查。
5. **Apply**: 若測試通過，使用 `replace_file_content` 將代碼合併回原檔，並刪除影子副本。

### 3.2 技能合規 (Skill Compliance)
每當載入 Expert Skill (如 `debugging`, `architect`) 後：
- 必須按照 Skill 定義的步驟執行。
- 任務結束前，必須調用 `verify_skill_used` 提交執行證據。

---

## 4. MCP 工具優先級 (L5-Composite)

**優先使用 L5 複合工具，避免使用低階 primitives (如 read_file)。**

1. **L0 Cognitive**: `sequential_thinking`, `smart_cycle_tool`
2. **L1 Skill**: `load_skill`, `analyze_project`, `verify_project`
3. **L2 Ops**: `project_tool`, `git_tool`, `search_tool`
4. **L3 Dev**: `debug_create_fix`, `log_tool`
5. **L4 Web**: `browser_tool`

**禁止行為**:
- 禁止使用 `run_command` 執行危險指令 (rm -rf)。
- 禁止在未備份 (`database_tool(backup)`) 的情況下修改 DB。

---

請嚴格執行此 Rules，並與上方的 **Workflows 全局規則 v5.0** 協同運作。

# AGENTS.md - 統一代理生態系統開發指南

**版本**: 3.3.1 | **更新日期**: 2026-01-11 | **目標版本**: Python 3.11+

---

## 1. 建置與開發命令

### 1.1 環境安裝

```bash
# 安裝專案與開發依賴
pip install -e ".[dev]"

# 安裝 Playwright 瀏覽器
playwright install chromium
```

### 1.2 執行伺服器

```bash
# GUI 模式
python launcher.py

# MCP stdio 模式 (供 Client 連接)
python launcher.py --stdio
# 或
python -m src.server --stdio
```

### 1.3 程式碼品質

```bash
# 程式碼檢查 (ruff)
ruff check .

# 自動修復
ruff check --fix .

# 類型檢查 (mypy - 如有配置)
mypy src/
```

### 1.4 測試執行

```bash
# 執行所有測試 (含覆蓋率檢查)
pytest

# 執行單一測試檔案
pytest tests/Verify_Core_Server_115_v3_2_0_20260111.py

# 執行特定測試類別
pytest tests/Verify_Core_Server_115_v3_2_0_20260111.py::TestServerConfig

# 執行特定測試方法
pytest tests/Verify_Core_Server_115_v3_2_0_20260111.py::TestServerConfig::test_default_config

# 執行比對檔名模式
pytest -k "Verify_Core"

# 不含覆蓋率報告
pytest --no-cov
```

### 1.5 版本發布

```bash
# 查看當前版本
python -m src.version current

# 升級版本 (major/minor/patch)
python -m src.version bump patch

# 生成變更日誌
python -m src.version changelog --since v3.3.0
```

---

## 2. 程式碼風格指南

### 2.1 語言規範

- **所有解釋、註解和文件字串必須使用繁體中文**
- 類別、公共方法必須有結構化 Docstring
- 禁止使用 `Any` 類型，除非絕對必要 (使用 `Optional[T]` 或 `Union[T1, T2]`)

### 2.2 Docstring 格式 (Google Style)

```python
def process_data(input_data: dict, timeout: int = 30) -> ProcessResult:
    """處理輸入資料並返回結果。

    Args:
        input_data: 待處理的資料字典，必須包含 'id' 和 'payload' 鍵
        timeout: 處理超時秒數，預設 30 秒

    Returns:
        ProcessResult: 包含 status, data, error_message 的結果物件

    Raises:
        ValueError: 當 input_data 缺少必要欄位時
        TimeoutError: 當處理超過 timeout 秒時

    Example:
        >>> result = process_data({'id': 1, 'payload': {}})
        >>> result.status
        'success'
    """
```

### 2.3 檔案結構模板

```python
"""
模組名稱
==========
模組簡短說明。
"""

###
# [Imports]
###
import json
from typing import Any, Dict, Optional

from src.utils import get_logger
from src.tools.database import get_db_manager

logger = get_logger(__name__)

# ... 類型定義 ...

# ... 函式實作 ...
```

### 2.4 Import 排序規範

```python
###
# [Imports]
###
# 標準庫
import json
from typing import Any, Dict, Optional, Literal
from datetime import datetime

# 第三方庫
import pytest
from pydantic import BaseModel

# 本地模組 (使用絕對導入)
from src.utils import get_logger
from src.tools.database import get_db_manager
```

### 2.5 命名慣例

| 類型 | 慣例 | 範例 |
|:-----|:-----|:-----|
| 類別 | PascalCase | `class DatabaseManager` |
| 函式/變數 | snake_case | `def get_db_manager()` |
| 常數 | UPPER_SNAKE_CASE | `DEFAULT_TIMEOUT = 30` |
| 私有成員 | _prefix | `_internal_cache` |
| 類型別名 | PascalCase | `DatabaseAction = Literal["query", "write"]` |
| 測試檔案 | `Verify_*.py` 或 `test_*.py` | `Verify_Core_Server.py` |
| 測試類別 | `Test*` | `class TestServerConfig` |
| 測試方法 | `test_*` | `def test_default_config(self)` |

### 2.6 類型註釋

```python
# 好的做法
def process_items(items: list[str], index: int) -> Optional[str]:
    ...

def handle_action(action: Literal["query", "write", "delete"]) -> dict[str, Any]:
    ...

# 避免
def process(items: list, index: int) -> Any:
    ...
```

### 2.7 複合工具 Action 定義

```python
from typing import Literal, Any, Dict

DatabaseAction = Literal[
    "query",
    "write",
    "schema",
    "backup",
    "restore",
    "optimize",
    "migration_status",
    "migrate",
    "rollback",
    "export"
]

async def handle_database_action(
    action: DatabaseAction,
    params: Dict[str, Any]
) -> Dict[str, Any]:
    ...
```

---

## 3. 錯誤處理規範

### 3.1 基本原則

- **永不吞噬異常**: 禁止空的 `except` 區塊
- 使用具體的異常類型
- 在適當層級處理錯誤，不要過早捕獲

### 3.2 錯誤報告格式

所有錯誤必須包含以下資訊：

```python
import traceback
import logging

logger = logging.getLogger(__name__)

def safe_operation(data: dict) -> Optional[Result]:
    try:
        return process(data)
    except ValueError as e:
        # 已知錯誤：記錄警告
        logger.warning(
            "資料驗證失敗",
            extra={
                "error_type": type(e).__name__,
                "error_message": str(e),
                "location": f"{__name__}:safe_operation:{e.__traceback__.tb_lineno}",
            }
        )
        return None
    except Exception as e:
        # 未知錯誤：記錄完整堆疊
        logger.error(
            "未預期的錯誤",
            extra={
                "error_type": type(e).__name__,
                "error_message": str(e),
                "traceback": traceback.format_exc(),
            },
            exc_info=True
        )
        raise
```

### 3.3 錯誤資訊清單

| 資訊 | 取得方式 |
|:-----|:---------|
| 錯誤類型 | `type(e).__name__` |
| 錯誤訊息 | `str(e)` |
| 發生位置 | `f"{__name__}:{func_name}:{e.__traceback__.tb_lineno}"` |
| 堆疊追蹤 | `traceback.format_exc()` |
| 時間戳記 | `datetime.utcnow().isoformat() + "Z"` |

---

## 4. 日誌記錄規範

### 4.1 日誌等級

| 等級 | 使用時機 | 範例 |
|:-----|:---------|:-----|
| DEBUG | 開發調試詳細資訊 | 變數值、流程追蹤 |
| INFO | 正常操作重要節點 | 服務啟動、請求完成 |
| WARNING | 可恢復異常狀況 | 重試成功、降級服務 |
| ERROR | 操作失敗但可繼續 | API 調用失敗 |
| CRITICAL | 系統無法繼續運行 | 資料庫連線斷開 |

### 4.2 結構化日誌

```python
from src.utils import get_logger

logger = get_logger(__name__)

# 使用 structured logging
logger.info("工具執行完成",
    tool_name="execute_sql",
    duration_ms=123.4,
    status="success"
)
```

---

## 5. 測試規範

### 5.1 測試檔案命名

- 整合測試: `Verify_*.py`
- 單元測試: `test_*.py`

### 5.2 測試命名格式

```python
def test_<功能>_<情境>_<預期結果>():
    """例如: test_login_with_invalid_password_returns_401"""
    pass
```

### 5.3 測試類別結構

```python
class TestServerConfig:
    """配置模組測試。"""

    def test_default_config(self):
        """測試預設配置值。"""
        config = AppConfig()
        assert config.server.name == "agent-runtime-mcp"
```

---

## 6. 專案結構

```
mcp-v3.3.0/
├── src/
│   ├── tools/
│   │   ├── composite/      # 複合工具 (12 Tools)
│   │   └── ...             # 原子工具
│   ├── cognitive/          # 認知引擎 vNext
│   ├── control_plane/      # HTTP API & Routes
│   ├── middleware/         # 中間件
│   ├── policy/             # 策略引擎
│   └── ...
├── tests/
│   └── Verify_*.py         # 整合測試
├── data/                   # 運行時資料
│   ├── cognitive.db        # 思考狀態資料庫
│   └── missions/           # 任務隔離空間
├── .ai/                    # AI 協作文檔
├── docs/
│   └── CODING_STANDARD.md  # 完整編碼標準
└── pyproject.toml          # 專案配置
```

---

## 7. 版本控制規範

### 7.1 Commit 訊息格式

```
<type>(<scope>): <subject>

feat: 新功能
fix: 修復 bug
docs: 文檔更新
style: 程式碼格式 (不影響邏輯)
refactor: 重構
test: 測試相關
chore: 建置/工具
```

### 7.2 範例

```
feat(database): 新增備份壓縮選項
fix(server): 修復會話隔離問題
docs(CODING_STANDARD): 更新錯誤處理規範
```

---

## 8. L5 工業級標準

### 8.1 TRC-V 循環

所有任務必須執行 **Task-Reference-Code-Verify** 循環：

1. **Task**: 理解需求，分解任務
2. **Reference**: 查閱相關代碼、文件、技能
3. **Code**: 實作解決方案
4. **Verify**: 執行測試驗證

### 8.2 治理閘門

- 使用 `verify_skill_used` 強制檢查 Checklist 合規性
- 確保代碼符合 CODING_STANDARD.md
- 執行 `agent-runtime-mcp_verify_project` 進行 L5 合規性測試

---

## 9. 常用工具

### 9.1 MCP 複合工具

| 工具 | 主要 Actions |
|:-----|:-------------|
| `browser_tool` | navigate, screenshot, click, type, dom |
| `database_tool` | query, write, schema, backup, migrate |
| `quality_tool` | style, test, complexity, security |
| `git_tool` | commit, diff, branch, log |
| `search_tool` | search, replace |
| `smart_cycle_tool` | manage_mission, execute_cycle |

### 9.2 專案記憶

```python
# 寫入專案記憶
memory_tool(action="write", key="design_decision", value="採用 Router Pattern")

# 讀取專案記憶
memory_tool(action="read", key="design_decision")
```

---

## 10. 溝通協議

在任務執行中使用標籤：

| 標籤 | 使用時機 |
|:-----|:---------|
| `[需要澄清]` | 需求不明確時 |
| `[障礙]` | 遇到技術障礙時 |
| `[Decision]` | 做出重要架構決策時 |
| `[風險提示]` | 發現潛在風險時 |
| `[進度更新]` | 報告任務進度時 |
