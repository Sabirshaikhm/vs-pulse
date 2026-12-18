FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    VISIONPULSE_PORT=8765 \
    VISIONPULSE_DATA_DIR=/var/data/backend

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends caddy ffmpeg libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY cctv-frontend/requirements.txt /tmp/frontend-requirements.txt
COPY cctv-backend/requirements.txt /tmp/backend-requirements.txt

RUN python -m pip install --index-url https://download.pytorch.org/whl/cpu \
        "torch>=2.2,<3" "torchvision>=0.17,<1" \
    && python -m pip install \
        -r /tmp/frontend-requirements.txt \
        -r /tmp/backend-requirements.txt "aiohttp>=3.11,<4"

COPY cctv-backend /app/cctv-backend
COPY cctv-frontend /app/cctv-frontend
COPY camera_bridge.py /app/camera_bridge.py
COPY deploy /app/deploy

WORKDIR /app/cctv-backend
RUN python -m backend.setup_models

WORKDIR /app/cctv-frontend
RUN ln -s /var/data/frontend /app/cctv-frontend/data

EXPOSE 10000

CMD ["bash", "/app/deploy/start-render.sh"]