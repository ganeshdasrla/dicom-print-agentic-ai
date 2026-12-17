FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=0
RUN pip install --no-cache-dir uv==0.11.8
COPY pyproject.toml uv.lock ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable
COPY data ./data
RUN useradd --uid 10001 --create-home copilot
USER copilot
EXPOSE 8000
CMD ["/app/.venv/bin/python", "-m", "uvicorn", "dicom_copilot.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
