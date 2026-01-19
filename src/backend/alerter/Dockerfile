FROM python:3.11-slim

WORKDIR /app

# Copy shared module as sibling
COPY backend/share /app/share

# Copy alerter module code
COPY backend/alerter /app/alerter

# Copy requirements from backend root
COPY backend/requirements.txt /app/requirements.txt

# Install dependencies
RUN pip install --no-cache-dir -r /app/requirements.txt

# Run with unbuffered output (-u) for real-time logs
CMD ["python3", "-u", "alerter/alerter_async.py", "--subscription", "alerter-sub"]
