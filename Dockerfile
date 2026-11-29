FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY templates templates
RUN mkdir /app/data && chown -R 10001:10001 /app
USER 10001:10001
EXPOSE 8000
CMD ["gunicorn","--workers","1","--threads","4","--bind","0.0.0.0:8000","app:app"]
