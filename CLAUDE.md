# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

### Environment Setup
```bash
# Automated setup (recommended)
./ai-agent-neo4j/scripts/setup.sh

# Manual setup
cd ai-agent-neo4j
brew install ollama docker
brew services start ollama
ollama pull nomic-embed-text
ollama pull llama3.2:3b
```

### Running the Application
```bash
# Start all services with Docker Compose
docker-compose up --build -d

# Check service health
docker-compose ps

# View logs
docker-compose logs -f
docker-compose logs ai-agent  # specific service
```

### Database Operations
```bash
# Setup Neo4j database schema and vector indexes
docker-compose exec ai-agent python database/neo4j_setup.py

# Reset database (removes all data)
docker-compose down -v
docker-compose up --build -d
docker-compose exec ai-agent python database/neo4j_setup.py
```

### Testing
```bash
# Run system tests
python ai-agent-neo4j/scripts/test_system.py

# Test individual components
python -m pytest  # if pytest is installed
```

### Stopping Services
```bash
docker-compose down       # Stop containers
docker-compose down -v    # Stop and remove volumes (full reset)
```

## Architecture Overview

This is a **local-first AI Agent** system built for Mac M2 Pro that combines:

- **LLM Orchestration**: LangGraph state management with Gemini 2.5 Flash Lite (primary) + Ollama (local fallback)
- **Vector Database**: Neo4j with native vector indexes (768-dimensional embeddings, cosine similarity)
- **Web Interface**: FastAPI backend with WebSocket support serving HTML/JavaScript frontend
- **Containerization**: Docker Compose orchestrating Neo4j + AI Agent services

### Key Components

**Backend Structure** (`ai-agent-neo4j/backend/`):
- `app/main.py` - FastAPI server with REST API and WebSocket endpoints
- `graph/agent_graph.py` - LangGraph workflow orchestration
- `graph/gemini_memory_agent.py` - 1M token persistent context agent
- `models/domain.py` - Pydantic models for Projects, Processes, Tasks
- `tools/project_tools.py` - Agent tools for CRUD operations
- `database/connection.py` - Neo4j driver and connection management
- `database/neo4j_setup.py` - Schema setup with vector indexes

**Domain Model** (Neo4j nodes and relationships):
- `Project` {id, name, description, owner, created_at, embedding}
- `ProcessTemplate` → `ProcessVersion` → `TaskTemplate`
- `ProcessInstance` → `TaskInstance` relationships
- Vector indexes on all text content for semantic search

**Agent Workflow** (LangGraph):
```
UserInput → ToolSelector → ToolExecutor → ResponseFormatter
```

**Available Tools**:
- `create_project(name, description, owner)`
- `list_projects()`  
- `create_process_template(name, description, tasks[])`
- `list_processes(project_id?)`
- `semantic_search(query, labels[], limit)`

### Service Architecture

**Docker Compose Services**:
- `neo4j` (port 7474/7687) - Graph database with APOC plugins
- `ai-agent` (port 8001) - Python FastAPI application

**External Dependencies**:
- Ollama (port 11434) - Local LLM/embeddings via `host.docker.internal`
- Gemini API - Cloud LLM (fallback to Ollama if no API key)

### Configuration

**Environment Variables** (in `ai-agent-neo4j/backend/.env`):
```bash
NEO4J_URI=bolt://neo4j:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password
GEMINI_API_KEY=your_api_key_here  # Optional
OLLAMA_HOST=http://host.docker.internal:11434
EMBEDDING_MODEL=nomic-embed-text
LLM_MODEL=llama3.2:3b
```

### Application URLs

When services are running:
- **Web Interface**: http://localhost:8001
- **API Documentation**: http://localhost:8001/docs  
- **Health Check**: http://localhost:8001/health
- **Neo4j Browser**: http://localhost:7474 (neo4j/password)

## Development Patterns

### Adding New Agent Tools
1. Implement function in `tools/project_tools.py`
2. Add tool selection logic in `graph/agent_graph.py:select_tools()`
3. Update domain models in `models/domain.py` if needed

### Vector Search Implementation
All text content is automatically embedded using:
- Primary: Gemini Text Embeddings (cloud)
- Fallback: Ollama nomic-embed-text (local)
- Storage: Neo4j node properties with vector indexes
- Query: `db.index.vector.queryNodes()` with cosine similarity

### Error Handling
The system includes comprehensive error handling with:
- Service health checks and retry logic
- Automatic LLM fallback (Gemini → Ollama)
- Database connection pooling and reconnection
- Docker container health monitoring

### Memory Management
The Gemini Memory Agent (`gemini_memory_agent.py`) provides:
- 1M token persistent context across sessions
- User preference learning and adaptation
- Feedback collection for continuous improvement
- Session-based conversation state

### Python Dependencies
Main packages (see `ai-agent-neo4j/backend/requirements.txt`):
- `langgraph` - Agent workflow orchestration
- `langchain` + `langchain-google-genai` - LLM integration  
- `neo4j` - Database driver
- `ollama` - Local LLM client
- `fastapi` + `uvicorn` - Web server
- `pydantic` - Data validation
- `sentence-transformers` - Embedding models

The system successfully runs on Apple Silicon (M2 Pro) with GPU acceleration for local embeddings and efficient hybrid cloud/local LLM processing.