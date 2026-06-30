FROM python:3.11-slim

WORKDIR /app

# Add this line - BEFORE pip install
ENV PIP_DEFAULT_TIMEOUT=120
# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    libssl-dev \
    libffi-dev \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy configuration files
COPY config/ /app/config/

# Copy application
COPY app.py /app/
COPY requirements.txt /app/

ENV PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/

# Install Python dependencies
RUN pip install -i https://mirrors.aliyun.com/pypi/simple/ --no-cache-dir -r requirements.txt

# Expose Flask port
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:5000/health')"

# Run Flask app
CMD ["python", "app.py"]