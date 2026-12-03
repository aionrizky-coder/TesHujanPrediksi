FROM python:3.12-slim
WORKDIR /app
COPY server.py index.html ./
RUN mkdir -p /cache && chown -R 65534:65534 /app /cache
ENV HOST=0.0.0.0 PORT=8765 RAIN_CACHE=/cache/forecast-cache.sqlite3 PYTHONUNBUFFERED=1
USER 65534:65534
EXPOSE 8765
CMD ["python","server.py"]
