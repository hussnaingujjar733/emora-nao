ARG EMORA_BUILD_TARGET=studio

FROM node:22-bookworm-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS studio
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt imageio-ffmpeg==0.6.0 \
    && ln -s "$(python -c 'from imageio_ffmpeg import get_ffmpeg_exe; print(get_ffmpeg_exe())')" /usr/local/bin/ffmpeg \
    && ffmpeg -version \
    && useradd --uid 10001 --create-home emora
COPY backend/ ./backend/
COPY hardware/ ./hardware/
COPY --from=frontend-build /app/frontend/dist/ ./frontend/dist/
RUN chmod -R a+rX /app/backend /app/frontend/dist /app/hardware
ENV EMORA_ENABLE_PAID_API=0 \
    EMORA_DB=/tmp/emora-demo.sqlite3 \
    EMORA_FRONTEND_DIR=/app/frontend/dist
USER emora
EXPOSE 10000
CMD ["python", "-m", "uvicorn", "backend.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "10000"]


FROM studio AS webots
USER root
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates curl libasound2 libatk1.0-0 libdbus-1-3 libegl1 libfreeimage3 \
        libgl1-mesa-dri libglib2.0-0 libglu1-mesa libgtk-3-0 libnss3 libpulse0 libsndio7.0 \
        libx11-xcb1 libxaw7 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
        libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxkbcommon-x11-0 libxrandr2 \
        libxrender1 libxslt1.1 xvfb \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -m 1777 /tmp/.X11-unix
RUN curl --http1.1 -fsSL --retry 4 --retry-all-errors -o /tmp/webots.deb \
      https://github.com/cyberbotics/webots/releases/download/R2025a/webots_2025a_amd64.deb \
    && echo '6253d58c9b625a83ed7b62cd85a640fd0542d441c48d633a60932208b40b0657  /tmp/webots.deb' | sha256sum -c - \
    && dpkg-deb -x /tmp/webots.deb /tmp/webots-package \
    && mv /tmp/webots-package/usr/local/webots /opt/webots \
    && rm -rf /tmp/webots.deb /tmp/webots-package
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libgl1-mesa-dri libegl1 libglx-mesa0 libxcb-glx0 mesa-utils && rm -rf /var/lib/apt/lists/*
COPY simulation/ ./simulation/
RUN python simulation/install_nao_assets.py /opt/webots \
    && chmod -R a+rX /app/simulation /opt/webots
ENV WEBOTS_EXECUTABLE=/opt/webots/webots \
    QT_X11_NO_MITSHM=1 \
    LP_NUM_THREADS=1 \
    ALSOFT_DRIVERS=null
USER emora
EXPOSE 7860
CMD ["python", "simulation/launch.py", "--serve", "--virtual-display"]


FROM webots AS webots-local-model
USER root
RUN --mount=type=cache,target=/var/cache/emora-local-model,sharing=locked \
    python simulation/install_local_model.py --directory /var/cache/emora-local-model \
    && install -d /opt/emora-local-model \
    && cp -a /var/cache/emora-local-model/qwen3-0.6b-q4_k_m.gguf \
        /var/cache/emora-local-model/Qwen3-LICENSE.txt \
        /var/cache/emora-local-model/llama-b13171 /opt/emora-local-model/ \
    && chmod -R a+rX /opt/emora-local-model
ENV EMORA_LLM_CTX_SIZE=1024 \
    EMORA_LLM_THREADS=2
USER emora
CMD ["python", "simulation/launch.py", "--serve", "--virtual-display", "--local-model", "/opt/emora-local-model/qwen3-0.6b-q4_k_m.gguf", "--llama-server", "/opt/emora-local-model/llama-b13171/llama-server"]


FROM ${EMORA_BUILD_TARGET} AS demo
