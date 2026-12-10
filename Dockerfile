FROM node:22-bookworm-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt imageio-ffmpeg==0.6.0 \
    && ln -s "$(python -c 'from imageio_ffmpeg import get_ffmpeg_exe; print(get_ffmpeg_exe())')" /usr/local/bin/ffmpeg \
    && ffmpeg -version \
    && useradd --uid 10001 --no-create-home emora
COPY backend/ ./backend/
COPY --from=frontend-build /app/frontend/dist/ ./frontend/dist/
RUN chmod -R a+rX /app/backend /app/frontend/dist
ENV EMORA_ENABLE_PAID_API=0 \
    EMORA_DB=/tmp/emora-demo.sqlite3 \
    EMORA_FRONTEND_DIR=/app/frontend/dist
USER emora
EXPOSE 10000
CMD ["python", "-m", "uvicorn", "backend.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "10000"]
