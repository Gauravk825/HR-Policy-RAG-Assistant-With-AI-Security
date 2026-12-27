FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=8501
WORKDIR /app

# Dependencies first, so editing code doesn't reinstall them.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY hr_assistant/ ./hr_assistant/
COPY data/ ./data/
COPY .streamlit/config.toml ./.streamlit/config.toml
COPY app.py ingest.py main.py evaluate.py demo_reliability.py redteam_test.py ./

# Run as an ordinary user, not root. It only needs to write storage/ and results/.
RUN useradd --create-home appuser && mkdir -p storage results && chown appuser storage results
USER appuser

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/_stcore/health')"

# XSRF and CORS protection stay at Streamlit's defaults (on).
CMD ["sh", "-c", "streamlit run app.py --server.port=${PORT} --server.address=0.0.0.0 --server.headless=true"]
