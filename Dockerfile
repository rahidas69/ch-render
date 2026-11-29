FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    xvfb \
    fluxbox \
    x11vnc \
    novnc \
    websockify \
    python3 \
    python3-pip \
    ca-certificates \
    fonts-liberation \
    && pip3 install --no-cache-dir --break-system-packages libsql \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY sync_sqlite.py start.sh ./
RUN chmod +x /app/start.sh

EXPOSE 10000

CMD ["/app/start.sh"]
