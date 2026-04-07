# L4 工業級編碼標準 (Industrial Grade Coding Standards)

**版本**：1.3.0  
**更新日期**：2026-01-08

---

## 1. 通用質量

### 1.1 語言規範
- **語言**：所有解釋、註解和文件字串必須使用**繁體中文**
- **類型安全性**：嚴格使用強型別，禁止 `Any` 除非絕對必要
- **文檔字串**：每個類別和公共方法都必須有結構化 Docstring

### 1.2 Docstring 格式 (Google Style)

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

---

## 2. 錯誤處理規範 ⚠️

### 2.1 基本原則 (通用)
- **永不吞噬異常**：禁止空的 catch 區塊
- **具體異常類型**：使用具體的異常/錯誤類型
- **錯誤傳播**：在適當層級處理，不要過早捕獲

### 2.2 錯誤報告必須包含 (所有語言)

| 資訊 | 必須 | 各語言取得方式 |
|:-----|:----:|:-------------|
| 錯誤類型 | ✅ | Python: `type(e).__name__` / JS: `error.name` / C++: `typeid(e).name()` |
| 錯誤訊息 | ✅ | Python: `str(e)` / JS: `error.message` / C: `strerror(errno)` |
| 發生位置 | ✅ | 檔案名 + 函數名 + **行號** |
| 堆疊追蹤 | ✅ | Python: `traceback` / JS: `error.stack` / C++: 需額外庫 |
| 時間戳記 | ✅ | ISO 8601 格式 |

---

### 2.3 Python 錯誤處理

```python
import traceback
import logging
from typing import Optional

logger = logging.getLogger(__name__)

def safe_operation(data: dict) -> Optional[Result]:
    """執行安全操作，完整錯誤追蹤。"""
    try:
        result = process(data)
        return result
        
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

---

### 2.4 JavaScript / TypeScript 錯誤處理

```typescript
// 獲取錯誤行號的輔助函數
function getErrorLocation(error: Error): string {
    const stack = error.stack || '';
    const lines = stack.split('\n');
    // 第二行通常是錯誤發生位置
    const match = lines[1]?.match(/at .+ \((.+):(\d+):(\d+)\)/);
    if (match) {
        return `${match[1]}:${match[2]}:${match[3]}`;
    }
    return 'unknown';
}

async function safeOperation(data: any): Promise<Result | null> {
    try {
        const result = await process(data);
        return result;
        
    } catch (error) {
        if (error instanceof ValidationError) {
            // 已知錯誤
            console.warn('驗證失敗', {
                errorType: error.name,
                errorMessage: error.message,
                location: getErrorLocation(error),
            });
            return null;
        }
        
        // 未知錯誤：記錄完整堆疊
        console.error('未預期的錯誤', {
            errorType: error instanceof Error ? error.name : 'Unknown',
            errorMessage: error instanceof Error ? error.message : String(error),
            stack: error instanceof Error ? error.stack : undefined,
            timestamp: new Date().toISOString(),
        });
        throw error;
    }
}
```

---

### 2.5 C 語言錯誤處理

```c
#include <stdio.h>
#include <errno.h>
#include <string.h>

// 錯誤報告巨集 - 自動附加檔名、行號、函數名
#define LOG_ERROR(msg) \
    fprintf(stderr, "[ERROR] %s:%d in %s(): %s (errno=%d: %s)\n", \
            __FILE__, __LINE__, __func__, msg, errno, strerror(errno))

#define LOG_ERROR_WITH_CONTEXT(msg, ...) \
    fprintf(stderr, "[ERROR] %s:%d in %s(): " msg "\n", \
            __FILE__, __LINE__, __func__, ##__VA_ARGS__)

// 錯誤傳播結構
typedef struct {
    int code;
    char message[256];
    char location[128];
} Error;

Error* create_error(int code, const char* msg) {
    Error* e = malloc(sizeof(Error));
    e->code = code;
    snprintf(e->message, 256, "%s", msg);
    snprintf(e->location, 128, "%s:%d", __FILE__, __LINE__);
    return e;
}

// 使用範例
int safe_operation(Data* data, Error** out_error) {
    FILE* f = fopen(data->path, "r");
    if (f == NULL) {
        LOG_ERROR("無法開啟檔案");
        *out_error = create_error(errno, strerror(errno));
        return -1;
    }
    
    // ... 業務邏輯
    
    fclose(f);
    return 0;
}
```

---

### 2.6 C++ 錯誤處理

```cpp
#include <iostream>
#include <stdexcept>
#include <source_location>  // C++20

// C++20: 使用 source_location 自動獲取行號
void log_error(
    const std::exception& e,
    const std::source_location& loc = std::source_location::current()
) {
    std::cerr << "[ERROR] " 
              << loc.file_name() << ":" << loc.line() 
              << " in " << loc.function_name() << "()\n"
              << "  Type: " << typeid(e).name() << "\n"
              << "  Message: " << e.what() << std::endl;
}

// C++11/14/17: 使用巨集
#define LOG_ERROR(e) \
    std::cerr << "[ERROR] " << __FILE__ << ":" << __LINE__ \
              << " in " << __func__ << "(): " << e.what() << std::endl

std::optional<Result> safe_operation(const Data& data) {
    try {
        return process(data);
        
    } catch (const ValidationError& e) {
        // 已知錯誤
        LOG_ERROR(e);
        return std::nullopt;
        
    } catch (const std::exception& e) {
        // 未知錯誤
        log_error(e);
        throw;  // 重新拋出
    }
}
```

---

### 2.7 Java 錯誤處理

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class SafeOperations {
    private static final Logger logger = LoggerFactory.getLogger(SafeOperations.class);
    
    public Optional<Result> safeOperation(Data data) {
        try {
            return Optional.of(process(data));
            
        } catch (ValidationException e) {
            // 已知錯誤
            logger.warn("驗證失敗: {} at {}:{}", 
                e.getMessage(), 
                e.getStackTrace()[0].getFileName(),
                e.getStackTrace()[0].getLineNumber());
            return Optional.empty();
            
        } catch (Exception e) {
            // 未知錯誤：記錄完整堆疊
            logger.error("未預期的錯誤", e);
            throw new RuntimeException(e);
        }
    }
    
    // 獲取錯誤位置
    private String getErrorLocation(Exception e) {
        StackTraceElement[] stack = e.getStackTrace();
        if (stack.length > 0) {
            return String.format("%s:%d in %s()",
                stack[0].getFileName(),
                stack[0].getLineNumber(),
                stack[0].getMethodName());
        }
        return "unknown";
    }
}
```

---

### 2.8 Go 錯誤處理

```go
package main

import (
    "fmt"
    "runtime"
    "log"
)

// 自定義錯誤類型，包含位置資訊
type AppError struct {
    Err      error
    Message  string
    File     string
    Line     int
    Function string
}

func (e *AppError) Error() string {
    return fmt.Sprintf("[%s:%d %s] %s: %v", 
        e.File, e.Line, e.Function, e.Message, e.Err)
}

// 包裝錯誤，自動附加位置
func WrapError(err error, message string) *AppError {
    pc, file, line, _ := runtime.Caller(1)
    fn := runtime.FuncForPC(pc).Name()
    
    return &AppError{
        Err:      err,
        Message:  message,
        File:     file,
        Line:     line,
        Function: fn,
    }
}

func safeOperation(data Data) (Result, error) {
    result, err := process(data)
    if err != nil {
        // 包裝錯誤，保留原始錯誤和位置
        return Result{}, WrapError(err, "處理資料失敗")
    }
    return result, nil
}

func main() {
    result, err := safeOperation(data)
    if err != nil {
        log.Printf("操作失敗: %v", err)
        // 輸出: 操作失敗: [/path/file.go:42 main.safeOperation] 處理資料失敗: original error
    }
}
```

---

### 2.9 Rust 錯誤處理

```rust
use std::error::Error;
use std::fmt;

// 自定義錯誤類型
#[derive(Debug)]
struct AppError {
    message: String,
    source: Option<Box<dyn Error>>,
    location: &'static std::panic::Location<'static>,
}

impl AppError {
    #[track_caller]  // 自動追蹤呼叫位置
    fn new(message: &str) -> Self {
        Self {
            message: message.to_string(),
            source: None,
            location: std::panic::Location::caller(),
        }
    }
    
    #[track_caller]
    fn with_source(message: &str, source: impl Error + 'static) -> Self {
        Self {
            message: message.to_string(),
            source: Some(Box::new(source)),
            location: std::panic::Location::caller(),
        }
    }
}

impl fmt::Display for AppError {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "[{}:{}] {}", 
            self.location.file(), 
            self.location.line(),
            self.message)
    }
}

// 使用 Result 進行錯誤處理
fn safe_operation(data: &Data) -> Result<Output, AppError> {
    let result = process(data)
        .map_err(|e| AppError::with_source("處理失敗", e))?;
    
    Ok(result)
}
```

---

### 2.10 獲取精確行號總結

| 語言 | 方法 |
|:-----|:-----|
| Python | `e.__traceback__.tb_lineno` |
| JavaScript | `new Error().stack` 解析 |
| C | `__LINE__`, `__FILE__`, `__func__` 巨集 |
| C++ | `std::source_location` (C++20) 或巨集 |
| Java | `e.getStackTrace()[0].getLineNumber()` |
| Go | `runtime.Caller(1)` |
| Rust | `#[track_caller]` + `Location::caller()` |

---

## 3. 日誌記錄規範

### 3.1 日誌等級使用

| 等級 | 使用時機 | 範例 |
|:-----|:---------|:-----|
| `DEBUG` | 開發調試用的詳細資訊 | 變數值、流程追蹤 |
| `INFO` | 正常操作的重要節點 | 服務啟動、請求完成 |
| `WARNING` | 可恢復的異常狀況 | 重試成功、降級服務 |
| `ERROR` | 操作失敗但程式可繼續 | API 調用失敗 |
| `CRITICAL` | 系統無法繼續運行 | 資料庫連線斷開 |

### 3.2 結構化日誌格式

```python
import logging
import json
from datetime import datetime

class StructuredLogger:
    """結構化日誌記錄器。"""
    
    def log(self, level: str, message: str, **context) -> None:
        """輸出結構化日誌。"""
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": level,
            "message": message,
            **context
        }
        print(json.dumps(log_entry, ensure_ascii=False), file=sys.stderr)

# 使用
logger = StructuredLogger()
logger.log("INFO", "工具執行完成", 
    tool_name="execute_sql",
    duration_ms=123.4,
    status="success"
)
```

---

## 4. 架構與模式

### 4.1 SOLID 原則
- **S**ingle Responsibility：每個類別只有一個改變的理由
- **O**pen/Closed：對擴展開放，對修改封閉
- **L**iskov Substitution：子類別可替換父類別
- **I**nterface Segregation：介面小而專一
- **D**ependency Inversion：依賴抽象，而非具體

### 4.2 設計模式應用

| 模式 | 適用場景 |
|:-----|:---------|
| 工廠模式 | 動態建立物件 (如工具註冊) |
| 單例模式 | 全域唯一實例 (如資料庫連線池) |
| 策略模式 | 可替換的演算法 |
| 觀察者模式 | 事件驅動通知 |
| 裝飾器模式 | 功能增強 (如日誌、權限) |

---

## 5. 測試規範

### 5.1 測試結構

```
tests/
├── unit/           # 單元測試 (無外部依賴)
├── integration/    # 整合測試 (含資料庫)
└── fixtures/       # 測試資料
```

### 5.2 測試命名

```python
def test_<功能>_<情境>_<預期結果>():
    """例如: test_login_with_invalid_password_returns_401"""
    pass
```

---

## 6. 版本控制規範

### 6.1 Conventional Commits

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

---

## 7. 溝通協議

| 標籤 | 使用時機 |
|:-----|:---------|
| `[需要澄清]` | 需求不明確時 |
| `[障礙]` | 遇到技術障礙時 |
| `[Decision]` | 做出重要架構決策時 |
| `[風險提示]` | 發現潛在風險時 |
| `[進度更新]` | 報告任務進度時 |

