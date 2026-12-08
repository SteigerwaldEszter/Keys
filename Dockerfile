
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    tzdata \
    openssl \
    && rm -rf /var/lib/apt/lists/*

ENV TZ=Europe/Budapest

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/KulcskezeloApp/ .

COPY backend/KulcskezeloApp/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

RUN sed -i '1s/^\xEF\xBB\xBF//; s/\r$//' /usr/local/bin/docker-entrypoint.sh

RUN chmod +x /usr/local/bin/docker-entrypoint.sh

ENV FLASK_APP=run.py
ENV FLASK_RUN_HOST=0.0.0.0

EXPOSE 5000

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
