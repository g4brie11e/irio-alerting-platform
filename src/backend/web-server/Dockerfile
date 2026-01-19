FROM python:3.11-slim

WORKDIR /app

# Copy shared module as sibling
COPY backend/share /app/share

# Copy web-server module code
COPY backend/web-server /app/web-server

# Copy requirements from backend root
COPY backend/requirements.txt /app/requirements.txt

# Install dependencies
RUN pip install --no-cache-dir -r /app/requirements.txt

# Expose Flask default port
EXPOSE 5000

# Run with unbuffered output (-u) for real-time logs
CMD ["python3", "-u", "web-server/app.py"]
