# Judge-friendly: one image, one command, no network needed at run time.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENTRYPOINT ["python", "-m", "vtf"]
# Default = full pipeline with evidence. Results land in the mounted /data/out.
CMD ["all", "--n", "150", "--seed", "42", "--out", "/data/out", "--with-tests"]
