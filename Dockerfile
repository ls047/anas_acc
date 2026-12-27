FROM python:3.13-slim

WORKDIR /app
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY accounting accounting
COPY api api
COPY run_api.py .

ENV HOST=0.0.0.0
ENV PORT=8000
ENV ANAS_DB=/data/anas_accounts.db
EXPOSE 8000

CMD ["python", "run_api.py"]
