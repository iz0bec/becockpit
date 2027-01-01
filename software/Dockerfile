# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
# BeCockpit senza Raspberry: il server gira sul computer, lo schermo e' un iPad, un telefono o un browser.
FROM python:3.13-slim
RUN pip install --no-cache-dir "aiohttp>=3.9,<4" "cryptography>=42" \
 && useradd --system --uid 10001 becockpit && mkdir /data && chown becockpit /data
COPY server /app/server
RUN chmod -R a+rX /app
USER becockpit
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 BECOCKPIT_CONTAINER=1
VOLUME /data
EXPOSE 8080
CMD ["python3", "/app/server/container.py", "/data"]
