FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=1 \
    WORKER_CPU_SECONDS=30 \
    WORKER_MEMORY_BYTES=805306368 \
    WORKER_FILE_BYTES=67108864 \
    FFMPEG_TIMEOUT_SECONDS=15 \
    TESSERACT_LANGUAGES=eng+hin+urd+guj

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg tesseract-ocr tesseract-ocr-guj tesseract-ocr-hin tesseract-ocr-urd \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir --disable-pip-version-check \
       "Pillow>=10,<13" "pytesseract>=0.3.13,<0.4" \
    && useradd --uid 65532 --no-create-home --shell /usr/sbin/nologin mediaiq

WORKDIR /opt/mediaiq
COPY media_worker.py transcription_backend.py transliteration_backend.py ./
USER 65532:65532

ENTRYPOINT ["python", "/opt/mediaiq/media_worker.py"]
