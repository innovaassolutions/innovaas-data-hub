FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY simulator.py .

RUN useradd -m -u 1000 simulator && chown -R simulator:simulator /app
USER simulator

EXPOSE 44818

ENV PYTHONUNBUFFERED=1
ENV MACHINE_ID=CW-L1-01
ENV ETHERNET_IP_PORT=44818

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import socket; s=socket.socket(); s.settimeout(1); s.connect(('localhost', 44818)); s.close()" || exit 1

CMD ["python", "simulator.py"]