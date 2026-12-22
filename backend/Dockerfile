FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py manage.py alembic.ini ./
COPY app ./app
COPY migrations ./migrations

RUN mkdir -p /app/uploads

EXPOSE 5051

CMD ["sh", "-c", "python manage.py setup && python main.py"]
