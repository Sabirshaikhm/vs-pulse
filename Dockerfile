FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    VISIONPULSE_PORT=8765 \
    VISIONPULSE_DATA_DIR=/var/data/backend

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY cctv-frontend/requirements.txt /tmp/frontend-requirements.txt
COPY cctv-backend/requirements.txt /tmp/backend-requirements.txt

RUN python -m pip install --index-url https://download.pytorch.org/whl/cpu \
        "torch>=2.2,<3" "torchvision>=0.17,<1" \
    && python -m pip install \
        -r /tmp/frontend-requirements.txt \
        -r /tmp/backend-requirements.txt

COPY cctv-backend /app/cctv-backend
COPY cctv-frontend /app/cctv-frontend

WORKDIR /app/cctv-backend
RUN python -m backend.setup_models

WORKDIR /app/cctv-frontend
RUN ln -s /var/data/frontend /app/cctv-frontend/data

EXPOSE 10000

CMD ["sh", "-c", "mkdir -p /var/data/frontend /var/data/backend && exec python -m streamlit run app.py --server.address 0.0.0.0 --server.port \"${PORT:-10000}\""]