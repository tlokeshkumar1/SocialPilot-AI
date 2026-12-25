FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 11001 -m pilot
COPY app app
COPY migrations migrations
COPY alembic.ini .
USER pilot
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--no-access-log"]
