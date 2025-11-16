# Use a specific, slim base image
FROM python:3.11-slim

# Set the working directory inside the container
WORKDIR /app

# Copy only the dependency file first to leverage Docker's build cache
COPY requirements.txt .

# Install dependencies securely and cleanly
RUN pip install --no-cache-dir -r requirements.txt

# Copy only the necessary application code for this specific service
COPY enrichment_worker/ ./enrichment_worker/
COPY connectors/ ./connectors/
COPY settings.py .

# Command to run the Celery worker (this will be overridden by docker-compose)
CMD ["celery", "-A", "enrichment_worker.tasks", "worker", "--loglevel=info"]
