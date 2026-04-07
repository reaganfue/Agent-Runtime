# ═══════════════════════════════════════════
# Agent Runtime MCP v4.0 — Docker Image
# ═══════════════════════════════════════════
# 輕量級 MCP Server 容器，支援 stdio 模式。
#
# Build:
#   docker build -t agent-runtime-mcp .
#
# Run (stdio mode):
#   docker run -i agent-runtime-mcp
#
# Run with custom runtime/:
#   docker run -i -v ./my-runtime:/app/runtime agent-runtime-mcp
# ═══════════════════════════════════════════

# Build Stage
FROM python:3.11-slim AS builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# 安裝依賴（分層快取）
COPY pyproject.toml ./
RUN pip install --user --no-cache-dir \
    "mcp>=1.0.0" \
    "pydantic>=2.0" \
    "pydantic-settings>=2.0" \
    "pyyaml>=6.0" \
    "structlog>=24.0" \
    "aiosqlite>=0.19" \
    "rich>=13.0"

# Runtime Stage
FROM python:3.11-slim AS runtime

# 安全：非 root 使用者
RUN groupadd -r mcp && useradd -r -g mcp -d /app -s /sbin/nologin mcp

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# 複製原始碼
COPY src/ src/
COPY runtime/ runtime/
COPY data/ data/
COPY launcher.py ./

# 建立必要目錄
RUN mkdir -p data/audits data/memory data/migrations logs \
    runtime/agents/_custom runtime/policies/_custom runtime/workflows/_custom \
    && chown -R mcp:mcp /app

# 切換到非 root
USER mcp

# 環境變數
ENV MCP_SERVER_MODE=production \
    PYTHONPATH=/app \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# 健康檢查
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "from src.bootstrap import RuntimeInitializer; r = RuntimeInitializer().health_check(); exit(0 if r.healthy else 1)"

# 預設啟動指令（stdio 模式）
ENTRYPOINT ["python", "-m", "src.server", "--stdio"]
