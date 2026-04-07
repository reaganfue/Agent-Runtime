# Sample Plugin — 外掛開發指南

此目錄是一個完整的外掛範例，展示如何為 MCP 伺服器開發外掛。

## 外掛系統架構

```
plugins/
└── your_plugin_name/      ← 外掛目錄名稱（自定義）
    ├── plugin.yaml        ← 外掛 Manifest（必要）
    ├── main.py            ← 工具實作（必要）
    └── README.md          ← 開發文件（建議）
```

伺服器啟動時，`PluginLoader` 會自動掃描 `plugins/` 目錄下的所有子目錄，
讀取每個 `plugin.yaml`，再載入對應的 entry_point Python 檔案，
並呼叫其中的 `register(mcp)` 函式完成工具註冊。

## 最小可運作外掛

建立外掛只需要兩個檔案：

**plugin.yaml**
```yaml
name: "my_plugin"         # 唯一識別碼，只允許小寫字母、數字、底線、連字號
version: "1.0.0"          # 語意化版本號
description: "我的外掛"
entry_point: "main.py"
permissions:
  - scope: "none"
    reason: "說明不需要任何系統資源的理由"
```

**main.py**
```python
from typing import Any

def register(mcp: Any) -> None:
    @mcp.tool()
    def my_tool(input: str) -> str:
        """工具描述（會顯示給 MCP 客戶端）。"""
        return f"處理結果：{input}"
```

`register()` 是外掛與載入器之間的唯一契約。在此函式內用 `@mcp.tool()` 裝飾的函式都會自動成為可呼叫的 MCP 工具。

## 工具設計守則

### 1. 文件字串是工具說明

`@mcp.tool()` 函式的 docstring 直接作為工具說明暴露給 MCP 客戶端。
應清楚說明工具做什麼、參數格式、回傳值。

### 2. 輸入驗證在工具入口完成

外部呼叫者傳入的參數應視為不可信。在工具函式第一層做驗證，
並以有意義的錯誤訊息回傳，而非讓例外向上傳播。

```python
@mcp.tool()
def safe_tool(value: str) -> str:
    """工具描述。"""
    if not value.strip():
        return "[my_plugin] 輸入錯誤：value 不可為空白"
    # 正常邏輯...
```

### 3. 純函式分離核心邏輯

將計算邏輯提取為獨立的純函式（不依賴外部狀態），方便撰寫單元測試。
工具函式只負責呼叫核心邏輯並處理錯誤。

### 4. 配置使用模組層級常數

外掛無法在執行期接收配置注入。需要可調整的行為時，使用模組層級常數，
或透過 `os.getenv()` 從環境變數讀取。

```python
import os
MY_SETTING = os.getenv("MY_PLUGIN_SETTING", "default_value")
```

## plugin.yaml 完整欄位說明

| 欄位 | 型別 | 必要 | 說明 |
|------|------|------|------|
| `name` | string | 是 | 唯一識別碼，格式：`^[a-z0-9_-]+$` |
| `version` | string | 是 | 語意化版本號，例如 `"1.0.0"` |
| `description` | string | 否 | 人類可讀的外掛描述 |
| `entry_point` | string | 否 | Python 入口檔案，預設為 `"main.py"` |
| `permissions` | list | 否 | 權限聲明清單，每項含 `scope` 和 `reason` |

**permissions.scope 可選值：**
- `none` — 無系統資源存取
- `filesystem` — 讀寫本地檔案
- `network` — 對外 HTTP 請求
- `database` — 存取資料庫連線
- `browser` — 控制瀏覽器實例

## 常見問題

**Q: 外掛載入失敗，看不到工具**

確認以下幾點：
1. `plugin.yaml` 中的 `name` 格式符合 `^[a-z0-9_-]+$`（無大寫、無空格）
2. `entry_point` 對應的 Python 檔案存在
3. `main.py` 中有 `def register(mcp)` 函式（非 async，無返回值）
4. `@mcp.tool()` 裝飾器正確套用

**Q: 外掛可以 import 其他 Python 套件嗎？**

可以。載入器會暫時將外掛目錄加入 `sys.path`，外掛可以 import 自身目錄內的子模組。
若需要第三方套件，該套件必須已安裝在伺服器的 Python 環境中。

**Q: 可以在 register() 之外執行初始化邏輯嗎？**

可以。模組層級的程式碼（如常數定義、logger 初始化）在模組首次載入時執行。
但避免在模組層級執行耗時或可能失敗的操作，否則會阻斷整個載入流程。
