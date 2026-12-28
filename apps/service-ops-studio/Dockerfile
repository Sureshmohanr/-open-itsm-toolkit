FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN groupadd -g 10001 studio && useradd -u 10001 -g studio -M studio && mkdir /data && chown studio:studio /data
COPY app.py engine.py ops.py governance.py governance_next.py intelligence.py service_levels.py auth.py ./
COPY web/ ./web/
USER 10001:10001
VOLUME ["/data"]
ENTRYPOINT ["python","app.py","--db","/data/studio.sqlite3"]
CMD ["--protected"]
