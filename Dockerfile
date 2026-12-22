FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
# pip ne sert plus une fois les dépendances installées : on le retire de l'image,
# avec les bibliothèques qu'il embarque (setuptools 70.3.0, CVE-2025-47273).
RUN pip install --no-cache-dir -r requirements.txt \
    && pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.*/ensurepip

COPY *.py ./
COPY frontend ./frontend

RUN mkdir data && useradd --system --uid 1000 huguette && chown -R huguette:huguette /app
USER huguette

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=3).status==200 else 1)"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
