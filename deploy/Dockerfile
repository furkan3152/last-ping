FROM python:3.13.18-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends git openssh-client && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md LICENSE deploy/versions.txt ./
COPY src src
RUN pip install --no-cache-dir -c versions.txt ".[data,chain]" cryptography
COPY deploy/nightly.py .
# Runs as root on purpose: only root can hand a stranger's file over to a user that owns nothing (see sandbox.py).
CMD ["python", "nightly.py"]
