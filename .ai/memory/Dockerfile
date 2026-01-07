# 使用官方 Python 輕量版映像檔
FROM python:3.11-slim

# 設定環境變數
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# 設定工作目錄
WORKDIR /app

# 安裝系統依賴 (Playwright 需要)
# 這裡安裝基本的構建工具和 Playwright 依賴
RUN apt-get update && apt-get install -y \
    curl \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# 複製專案依賴文件
COPY pyproject.toml .

# 安裝 Python 依賴
RUN pip install --upgrade pip && \
    pip install -e ".[dev]"

# 安裝 Playwright 瀏覽器
RUN playwright install --with-deps chromium

# 複製源碼
COPY src/ src/
COPY launcher.py .
COPY run_functional_tests.py .

# 創建非 root 用戶以提高安全性
RUN useradd -m mcpuser && chown -R mcpuser:mcpuser /app
USER mcpuser

# 暴露端口 (雖然 MCP 通常使用 stdio，但也可能通過 SSE/HTTP 運作)
# EXPOSE 8000

# 預設啟動命令 (stdio 模式)
CMD ["python", "-m", "src.server", "--stdio"]
