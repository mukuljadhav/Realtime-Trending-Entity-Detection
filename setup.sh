#!/bin/bash

echo "🚀 Starting Dynamic Knowledge Graph System..."
echo ""

echo "📦 Step 1: Starting Neo4j with Docker Compose..."
docker-compose up -d

echo ""
echo "⏳ Waiting for Neo4j to be ready (this may take 30-60 seconds)..."
sleep 10

MAX_RETRIES=12
RETRY_COUNT=0
until curl -f http://localhost:7474 > /dev/null 2>&1; do
  RETRY_COUNT=$((RETRY_COUNT + 1))
  if [ $RETRY_COUNT -ge $MAX_RETRIES ]; then
    echo "❌ Neo4j failed to start after 60 seconds. Check logs with: docker logs kg-neo4j"
    exit 1
  fi
  echo "   Still waiting for Neo4j..."
  sleep 5
done

echo ""
echo "✅ Neo4j is ready!"
echo ""
echo "📊 Neo4j Browser: http://localhost:7474"
echo "   Username: neo4j"
echo "   Password: knowledge_graph_2025"
echo ""
echo "🔌 Bolt Connection: bolt://localhost:7687"
echo ""

read -p "Press Enter to initialize Neo4j schema..."

echo ""
echo "🔧 Step 2: Creating Neo4j schema..."
python src/db/neo4j_client.py

echo ""
echo "🤖 Step 3: Setting up Ollama (for news generation)..."

if ! command -v ollama &> /dev/null; then
    echo "   Ollama not found. Installing..."
    curl -fsSL https://ollama.com/install.sh | sh
    if [ $? -ne 0 ]; then
        echo "   ⚠️  Failed to install Ollama. You can manually install later:"
        echo "      curl -fsSL https://ollama.com/install.sh | sh"
    else
        echo "   ✅ Ollama installed successfully!"
    fi
else
    echo "   ✅ Ollama already installed"
fi

if command -v ollama &> /dev/null; then
    echo ""
    echo "   Starting Ollama service..."
    ollama serve > /dev/null 2>&1 &
    OLLAMA_PID=$!
    sleep 3
    
    echo "   Pulling llama3.2 model (this may take 2-5 minutes)..."
    ollama pull llama3.2
    
    if [ $? -eq 0 ]; then
        echo "   ✅ Model llama3.2 ready!"
    else
        echo "   ⚠️  Failed to pull model. You can manually pull later:"
        echo "      ollama pull llama3.2"
    fi
fi

echo ""
echo "🎉 Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Install Python dependencies: pip install -r requirements.txt"
echo "  2. Download spaCy model: python -m spacy download en_core_web_lg"
echo "  3. Run the pipeline: python pipeline.py"
echo ""
echo "Optional - Test Ollama:"
echo "  ollama run llama3.2 'Hello'"
echo ""
echo "To stop Neo4j: docker-compose down"
echo "To view Neo4j logs: docker-compose logs -f neo4j"
