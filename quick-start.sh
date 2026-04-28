#!/bin/bash
# Quick start script for code-judge

set -e

echo "🚀 Code Judge - Quick Start"
echo "============================"

# Check prerequisites
echo "\n✓ Checking prerequisites..."

if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install Python 3.11+"
    exit 1
fi

if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker"
    exit 1
fi

if ! docker ps &> /dev/null; then
    echo "❌ Docker daemon not running. Please start Docker"
    exit 1
fi

echo "  ✓ Python: $(python3 --version)"
echo "  ✓ Docker: $(docker --version)"

# Setup environment
echo "\n✓ Setting up environment..."

if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "  ⚠ Created .env file - edit it and add your OPENAI_API_KEY"
else
    echo "  ✓ .env file exists"
fi

# Install dependencies
echo "\n✓ Installing dependencies..."
pip install -e . > /dev/null 2>&1
echo "  ✓ Dependencies installed"

# Create cache directory
mkdir -p cache
echo "  ✓ Cache directory ready"

# Show next steps
echo "\n📋 To get started:"
echo ""
echo "1. Add your Anthropic API key to .env:"
echo "   ANTHROPIC_API_KEY=sk-ant-your-key-here"
echo ""
echo "2. Run tests (optional):"
echo "   pytest tests/ -v"
echo ""
echo "3. Start the API server (Terminal 1):"
echo "   export ANTHROPIC_API_KEY=\$(grep ANTHROPIC_API_KEY .env | cut -d= -f2)"
echo "   uvicorn app.api:app --reload --port 8000"
echo ""
echo "4. Start the UI (Terminal 2):"
echo "   streamlit run app/ui.py --server.port=8501"
echo ""
echo "5. Open your browser:"
echo "   http://localhost:8501"
echo ""
echo "📚 For more testing options, see LOCAL_TESTING.md"
echo ""
echo "✅ Setup complete!"
