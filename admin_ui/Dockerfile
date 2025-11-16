# Use a specific, slim base image
FROM python:3.11-slim

# Set the working directory inside the container
WORKDIR /app

# Copy only the dependency file first to leverage Docker's build cache
COPY requirements.txt .

# Install dependencies securely and cleanly
RUN pip install --no-cache-dir -r requirements.txt

# Copy only the necessary application code for this specific service
COPY admin_ui/ ./admin_ui/
COPY connectors/ ./connectors/
COPY settings.py .
COPY initialize_config_db.py .
COPY migration_tool/ ./migration_tool/

# Expose the port the app runs on
EXPOSE 8501

# Command to run the Streamlit application
CMD ["streamlit", "run", "admin_ui/app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
