# Dockerfile — recipe for a server that runs our backend.
# hosts (Koyeb/Render/etc.) read this and build the exact same box every deploy.
FROM python:3.13-slim

WORKDIR /app

# install dependencies first (docker caches this layer -> faster rebuilds)
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# then copy the actual code
COPY backend/ .

# hosts inject their own $PORT env var
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
