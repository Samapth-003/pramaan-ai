FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml LICENSE README.md constraints-api.txt ./
COPY src ./src
RUN python -m pip install --no-cache-dir -c constraints-api.txt ".[api]"
USER 65534:65534
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "pramaan.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
