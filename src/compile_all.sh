#!/bin/bash
set -e

echo "🐳 Building Docker images for alerting platform..."

# Change to src directory (where docker-compose.yaml and Dockerfiles are)
cd "$(dirname "$0")"

# Build all images with proper tags
echo "📦 Building alerting-selector..."
docker build -t alerting-selector:latest -f backend/selector/Dockerfile .

echo "📦 Building alerting-prober..."
docker build -t alerting-prober:latest -f backend/prober/Dockerfile .

echo "📦 Building alerting-alerter..."
docker build -t alerting-alerter:latest -f backend/alerter/Dockerfile .

echo "📦 Building alerting-web-server..."
docker build -t alerting-web-server:latest -f backend/web-server/Dockerfile .

# Clean up dangling images to avoid clutter
echo "🧹 Cleaning up dangling images..."
docker image prune -f

echo "✅ All images built successfully!"
echo ""
echo "Images created:"
docker images | grep "alerting-"
