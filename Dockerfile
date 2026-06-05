FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project

COPY . .

# Port for the optional Streamlit UI (see README for the run command).
EXPOSE 8501

ENTRYPOINT ["uv", "run", "python", "main.py"]
