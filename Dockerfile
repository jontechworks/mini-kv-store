# Use a lightweight Python image
FROM python:3.11-slim

# Don't buffer logs (so you see them immediately)
ENV PYTHONUNBUFFERED=1

# Create app directory
WORKDIR /app

# Copy dependency list first (better for caching)
COPY requirements.txt /app/requirements.txt

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the app code
COPY . /app

# Expose port (actual value will be set by PORT env var)
EXPOSE 5000
EXPOSE 5001

# Default command: run our node
CMD ["python", "node.py"]
