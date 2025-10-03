FROM python:3.11-alpine

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir requests docker

# Copy monitor script
COPY monitor.py /app/monitor.py
RUN chmod +x /app/monitor.py

# Run as non-root user for security
RUN addgroup -g 1000 monitor && \
    adduser -D -u 1000 -G monitor monitor && \
    chown -R monitor:monitor /app

USER monitor

CMD ["python", "-u", "/app/monitor.py"]