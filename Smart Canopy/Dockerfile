FROM node:22-bookworm-slim AS frontend
WORKDIR /ui
COPY dashboard/package.json dashboard/package-lock.json ./
RUN npm ci --include=dev --no-audit --no-fund
COPY dashboard/tsconfig.json ./
COPY dashboard/crosswalk ./crosswalk
RUN npm run crosswalk:render

FROM python:3.11-slim-bookworm
WORKDIR /app
ENV SHADY_PUBLIC=1 PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
ENV YOLO_CONFIG_DIR=/tmp/shady-yolo MPLCONFIGDIR=/tmp/shady-mpl HOME=/tmp \
    YOLO_AUTOINSTALL=false OPENCV_FFMPEG_THREADS=1 OPENCV_FFMPEG_CAPTURE_OPTIONS="protocol_whitelist;file" OPENCV_IO_MAX_IMAGE_PIXELS=8847360
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --only-binary=:all: --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.11.0+cpu torchvision==0.26.0+cpu
COPY requirements/render.txt ./requirements/render.txt
RUN pip install --only-binary=:all: --no-cache-dir -r requirements/render.txt
COPY src/shady ./src/shady
COPY config/*.example.yaml ./config/
COPY models/yolo11n.pt ./models/
COPY models/crosswalk/forest_initial.joblib ./models/crosswalk/
COPY data/synthetic/crosswalk/scenarios.csv ./data/synthetic/crosswalk/
COPY reports/crosswalk/metrics/*.json ./reports/crosswalk/metrics/
COPY reports/energy-coverage/metrics/comparison.json ./reports/energy-coverage/metrics/
COPY reports/energy/figures/placement.png ./reports/energy/figures/
COPY --from=frontend /ui/crosswalk-dist ./dashboard/crosswalk-dist
RUN touch models/demo-tracks.json && chown 10001:10001 models/demo-tracks.json
USER 10001:10001
RUN python -c "import lap, imageio_ffmpeg, websockets; from shady.api.crosswalk import app; from shady.api.vision import build_demo_cache; imageio_ffmpeg.get_ffmpeg_exe(); build_demo_cache()"
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn shady.api.crosswalk:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --ws-max-size 4194304 --ws-max-queue 2 --ws-per-message-deflate false --no-access-log"]
