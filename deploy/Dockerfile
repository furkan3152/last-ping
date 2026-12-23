FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git openssh-client && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src src
RUN pip install --no-cache-dir ".[data,chain]" cryptography
COPY deploy/nightly.py .
# Runs as root on purpose: only root can hand a stranger's file over to a user that owns nothing (see sandbox.py).
CMD ["python", "nightly.py"]
