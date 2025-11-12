#!/bin/bash

# Quick Start Script for Databricks Pipeline Debugger
# This script sets up the local development environment

set -e  # Exit on error

echo "🚀 Databricks Pipeline Debugger - Quick Start"
echo "=============================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check prerequisites
echo "📋 Checking prerequisites..."

# Check Docker
if ! command -v docker &> /dev/null; then
    echo -e "${RED}❌ Docker is not installed. Please install Docker Desktop first.${NC}"
    echo "   Download from: https://www.docker.com/products/docker-desktop"
    exit 1
fi
echo -e "${GREEN}✅ Docker is installed${NC}"

# Check Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}❌ Docker Compose is not installed.${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Docker Compose is installed${NC}"

# Check Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python 3 is not installed.${NC}"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
if (( $(echo "$PYTHON_VERSION < 3.11" | bc -l) )); then
    echo -e "${YELLOW}⚠️  Python 3.11+ recommended. You have Python $PYTHON_VERSION${NC}"
else
    echo -e "${GREEN}✅ Python $PYTHON_VERSION is installed${NC}"
fi

echo ""
echo "🐳 Starting Docker services..."
docker-compose up -d

# Wait for services to be healthy
echo "⏳ Waiting for services to be ready..."
sleep 10

# Check service health
if docker-compose ps | grep -q "Up"; then
    echo -e "${GREEN}✅ Docker services are running${NC}"
else
    echo -e "${RED}❌ Some services failed to start. Check with: docker-compose ps${NC}"
    exit 1
fi

echo ""
echo "🐍 Setting up Python environment..."

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo -e "${GREEN}✅ Virtual environment created${NC}"
else
    echo -e "${YELLOW}ℹ️  Virtual environment already exists${NC}"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo -e "${GREEN}✅ Dependencies installed${NC}"

echo ""
echo "⚙️  Checking configuration..."

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo -e "${YELLOW}⚠️  Please edit .env file with your API credentials:${NC}"
    echo "   - JIRA_URL, JIRA_USERNAME, JIRA_API_TOKEN"
    echo "   - GITLAB_URL, GITLAB_TOKEN, GITLAB_PROJECT_ID"
    echo "   - OPENAI_API_KEY or ANTHROPIC_API_KEY"
    echo ""
    echo "   Run: nano .env"
    echo ""
    read -p "Press Enter when you've configured .env file..."
else
    echo -e "${GREEN}✅ .env file exists${NC}"
fi

# Initialize database
echo ""
echo "🗄️  Initializing database..."
if [ -f "scripts/init_db.py" ]; then
    python scripts/init_db.py
    echo -e "${GREEN}✅ Database initialized${NC}"
else
    echo -e "${YELLOW}⚠️  Database initialization script not found (will be created during implementation)${NC}"
fi

echo ""
echo "=============================================="
echo -e "${GREEN}🎉 Setup Complete!${NC}"
echo "=============================================="
echo ""
echo "📍 Services running:"
echo "   - PostgreSQL:      http://localhost:5432"
echo "   - Redis:           http://localhost:6379"
echo "   - Spark Master:    http://localhost:8080"
echo "   - Spark Worker:    http://localhost:8081"
echo "   - Adminer (DB UI): http://localhost:8082"
echo "   - Prometheus:      http://localhost:9090"
echo "   - Grafana:         http://localhost:3000"
echo ""
echo "🚀 Next steps:"
echo "   1. Activate virtual environment: source venv/bin/activate"
echo "   2. Run the agent system:         python -m src.main"
echo "   3. View logs:                    tail -f logs/application.log"
echo ""
echo "📚 Documentation:"
echo "   - README:            cat README.md"
echo "   - Technical Spec:    cat TECHNICAL_SPEC.md"
echo "   - Setup Guide:       cat docs/SETUP_GUIDE.md"
echo "   - Local Dev:         cat docs/LOCAL_DEVELOPMENT.md"
echo ""
echo "🛑 To stop services:"
echo "   docker-compose down"
echo ""
echo "Happy debugging! 🐛🔍"
