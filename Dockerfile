FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 OPENCV_FOR_THREADS_NUM=1 \
    PASSPORT_ENV=production PASSPORT_MAX_INFLIGHT=1 \
    PASSPORT_DEFAULT_MODEL=fastmrz-td3 PASSPORT_MODELS=fastmrz-td3 \
    PASSPORT_MAX_BYTES=10485760 PASSPORT_MAX_PIXELS=16000000 PORT=10000

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-eng libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 reader
WORKDIR /app
COPY requirements.txt requirements-fastmrz.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements-fastmrz.txt \
    && python -m pip check
COPY passport_reader/*.py ./passport_reader/
COPY demo/ ./demo/
COPY evaluation/holdout/samples/fin.png ./evaluation/holdout/samples/
COPY evaluation/samples/kaya-names-hidden.png ./evaluation/samples/
COPY datasets/samples/test-b-conflict.png ./datasets/samples/
COPY scripts/serve.py ./scripts/serve.py
USER reader
RUN python -c "import os, secrets; os.environ['PASSPORT_API_KEY'] = secrets.token_urlsafe(40); from demo import ASSETS, index; assert index().body and all(p.is_file() for p in ASSETS.values()); from passport_reader.api import warm_ocr; warm_ocr()"
EXPOSE 10000
CMD ["python", "-m", "scripts.serve", "--container"]
