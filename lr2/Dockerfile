FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LAB2_DATA_DIR=/app/data

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY *.py .
COPY routes/ routes/
COPY ui/ ui/

EXPOSE 8101 8102 8103 8104 8105
ENTRYPOINT ["python", "-m", "uvicorn"]
CMD ["main:catalog_app", "--host", "0.0.0.0", "--port", "8102"]
