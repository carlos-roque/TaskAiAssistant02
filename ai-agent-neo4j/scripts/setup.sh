#!/bin/bash

# AI Agent Setup Script for MacBook Pro M2
# This script sets up the complete AI Agent environment

set -e  # Exit on any error

echo "🚀 Starting AI Agent Setup for MacBook Pro M2..."

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running on macOS
if [[ "$OSTYPE" != "darwin"* ]]; then
    print_error "This script is designed for macOS. Please run on MacBook Pro M2."
    exit 1
fi

# Check if Homebrew is installed
if ! command -v brew &> /dev/null; then
    print_error "Homebrew is not installed. Please install Homebrew first:"
    echo "  /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
    exit 1
fi

print_success "Homebrew detected"

# Check if we're in the right directory
if [[ ! -f "docker-compose.yml" ]]; then
    print_error "Please run this script from the ai-agent-neo4j root directory"
    exit 1
fi

# 1. Install Ollama if not already installed
print_status "Checking Ollama installation..."
if ! command -v ollama &> /dev/null; then
    print_status "Installing Ollama..."
    brew install ollama
    print_success "Ollama installed"
else
    print_success "Ollama already installed"
fi

# 2. Start Ollama service
print_status "Starting Ollama service..."
brew services start ollama || true
sleep 5

# 3. Download required models
print_status "Downloading Ollama models..."
ollama pull nomic-embed-text
ollama pull llama3.2:3b
print_success "Ollama models downloaded"

# 4. Install Docker if not already installed
print_status "Checking Docker installation..."
if ! command -v docker &> /dev/null; then
    print_warning "Docker not found. Please install Docker Desktop for Mac:"
    echo "  https://docs.docker.com/desktop/install/mac-install/"
    echo "After installing Docker, please rerun this script."
    exit 1
else
    print_success "Docker detected"
fi

# 5. Check if Docker is running
if ! docker info &> /dev/null; then
    print_error "Docker is not running. Please start Docker Desktop and rerun this script."
    exit 1
fi

# 6. Set up environment variables
print_status "Setting up environment configuration..."
if [[ ! -f "backend/.env" ]]; then
    cp backend/.env.example backend/.env 2>/dev/null || true
fi

# Ask for Gemini API key if not set
if grep -q "your_gemini_api_key_here" backend/.env 2>/dev/null; then
    echo ""
    print_warning "Gemini API key not configured."
    echo "Enter your Gemini API key (or press Enter to use Ollama only):"
    read -r gemini_key
    if [[ -n "$gemini_key" ]]; then
        sed -i '' "s/your_gemini_api_key_here/$gemini_key/" backend/.env
        print_success "Gemini API key configured"
    else
        print_status "Will use Ollama for LLM and embeddings"
    fi
fi

# 7. Build and start the services
print_status "Building and starting Docker services..."
docker-compose down --remove-orphans 2>/dev/null || true
docker-compose up --build -d

# 8. Wait for services to be ready
print_status "Waiting for services to be ready..."
sleep 30

# 9. Check if services are healthy
print_status "Checking service health..."

# Check Neo4j
echo "Checking Neo4j..."
for i in {1..30}; do
    if curl -s http://localhost:7474 > /dev/null; then
        print_success "Neo4j is ready"
        break
    fi
    if [[ $i -eq 30 ]]; then
        print_error "Neo4j failed to start"
        exit 1
    fi
    sleep 2
done

# Check AI Agent API
echo "Checking AI Agent API..."
for i in {1..30}; do
    if curl -s http://localhost:8000/health > /dev/null; then
        print_success "AI Agent API is ready"
        break
    fi
    if [[ $i -eq 30 ]]; then
        print_error "AI Agent API failed to start"
        exit 1
    fi
    sleep 2
done

# 10. Run database setup
print_status "Setting up Neo4j database schema..."
docker-compose exec ai-agent python database/neo4j_setup.py

# 11. Display final status
echo ""
echo "🎉 AI Agent Setup Complete!"
echo ""
echo "Services are running:"
echo "  • AI Agent Web Interface: http://localhost:8000"
echo "  • AI Agent API: http://localhost:8000/docs"
echo "  • Neo4j Browser: http://localhost:7474"
echo "  • Ollama: http://localhost:11434"
echo ""
echo "Credentials:"
echo "  • Neo4j Username: neo4j"
echo "  • Neo4j Password: password"
echo ""
echo "To stop the services:"
echo "  docker-compose down"
echo ""
echo "To view logs:"
echo "  docker-compose logs -f"
echo ""
print_success "Setup completed successfully!"