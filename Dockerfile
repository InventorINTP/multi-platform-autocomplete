# One image for both front ends: on Apify (APIFY_IS_AT_HOME=1) it runs the Actor, elsewhere the RapidAPI server.
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app/src:/app PORT=8000
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY app ./app
COPY actor_main.py ./
EXPOSE 8000
CMD ["sh", "-c", "if [ -n \"$APIFY_IS_AT_HOME\" ]; then python actor_main.py; else uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1; fi"]
