FROM python:3.12-slim

WORKDIR /app

# Install deps first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app.py gplane_1.py ./
COPY templates/ templates/

# SQLite data lives in a volume so it survives rebuilds
VOLUME /app/data

EXPOSE 5000

CMD ["python", "app.py"]
