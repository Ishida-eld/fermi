# Stage 1: Build Frontend
FROM node:18-slim AS build
WORKDIR /app
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
# Build output will be in /app/dist (default Vite)
RUN npm run build

# Stage 2: Backend & Final Image
FROM python:3.11-slim
ENV REFRESH_DATE=2025-12-24_1255

# Install system dependencies (ffmpeg is crucial for video processing)
RUN apt-get update && apt-get install -y \
    ffmpeg \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements first for cache efficiency
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code from context
COPY . .

# Copy built frontend from Stage 1
# Vite builds to 'dist' by default. We copy it to 'frontend/dist' to match server.py expectation
COPY --from=build /app/dist /app/frontend/dist

# Create necessary directories
RUN mkdir -p /app/jobs_data /app/temp_assets /app/generated_images /app/local_storage

# Set environment variables with defaults
ENV VOICEVOX_BASE_URL=http://localhost:50021
ENV PORT=8080
ENV TZ=Asia/Tokyo

# Expose port (Cloud Run defaults to 8080)
EXPOSE 8080

# Command to run the application using uvicorn
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
