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
COPY requirements/render.txt ./requirements/render.txt
RUN pip install --only-binary=:all: --no-cache-dir -r requirements/render.txt
COPY src/shady ./src/shady
COPY config/*.example.yaml ./config/
COPY models/crosswalk/forest_initial.joblib ./models/crosswalk/
COPY data/synthetic/crosswalk/scenarios.csv ./data/synthetic/crosswalk/
COPY reports/crosswalk/metrics/*.json ./reports/crosswalk/metrics/
COPY reports/energy-coverage/metrics/comparison.json ./reports/energy-coverage/metrics/
COPY reports/energy/figures/placement.png ./reports/energy/figures/
COPY --from=frontend /ui/crosswalk-dist ./dashboard/crosswalk-dist
USER 10001:10001
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn shady.api.crosswalk:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --no-access-log"]
