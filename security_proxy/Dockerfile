# Use a specific, slim base image
FROM python:3.11-slim

# Set the working directory inside the container
WORKDIR /app

# Copy only the dependency file first to leverage Docker's build cache
COPY requirements.txt .

# Install dependencies securely and cleanly
RUN pip install --no-cache-dir -r requirements.txt

# Copy only the necessary application code for this specific service
COPY security_proxy/ ./security_proxy/
COPY connectors/ ./connectors/
COPY settings.py .

# Install curl for health checks
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

# Expose the port the app runs on
EXPOSE 8001

# Command to run the FastAPI application
CMD ["uvicorn", "security_proxy.main:app", "--host", "0.0.0.0", "--port", "8001"]
