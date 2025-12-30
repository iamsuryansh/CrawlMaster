FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browsers
RUN playwright install chromium
RUN playwright install-deps chromium

# Copy application code
COPY app/ ./app/
COPY worker/ ./worker/
COPY config.yaml .

# Create non-root user
RUN useradd -m -u 1000 crawler && \
    chown -R crawler:crawler /app

USER crawler

# Run worker
CMD ["python", "-m", "worker.crawler_worker"]
