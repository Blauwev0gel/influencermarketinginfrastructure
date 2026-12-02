FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 -m imi && mkdir /data && chown imi:imi /data
COPY app.py .
COPY templates templates
COPY static static
USER imi
ENV IMI_DB=/data/data.sqlite3
EXPOSE 8000
CMD ["gunicorn","--bind","0.0.0.0:8000","--workers","2","app:app"]
