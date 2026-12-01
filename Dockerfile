FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements-runtime.txt ./
RUN python -m pip install --no-cache-dir -r requirements-runtime.txt
COPY app.py ./
COPY frontend ./frontend
COPY config/*.py ./config/
COPY input ./input
COPY processor ./processor
COPY tool ./tool
COPY utils ./utils
COPY web ./web
COPY examples/internal ./data/internal
# The named volume belongs to the application user on first creation.
RUN useradd --uid 10001 --create-home opinion && mkdir -p /data /worker-data && chown opinion:opinion /data /worker-data
USER opinion
EXPOSE 9000
CMD ["python", "app.py", "api", "--host", "0.0.0.0", "--port", "9000"]
