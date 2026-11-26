FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 DATA_DIR=/app/data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home civic && mkdir /app/data && chown civic:civic /app/data
COPY --chown=civic:civic app.py ./
COPY --chown=civic:civic static ./static
COPY --chown=civic:civic templates ./templates
USER civic
EXPOSE 8000
CMD ["sh","-c","uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"]
