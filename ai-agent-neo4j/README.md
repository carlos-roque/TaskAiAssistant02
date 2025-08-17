# Local AI Agent with LangGraph + Neo4j Native Vectors

A local-first AI Agent for Mac M2 Pro that demonstrates the MVP requirements:

🎯 **MVP Features Implemented:**
- ✅ Gemini 2.5 Flash Lite (primary reasoning LLM)
- ✅ LangGraph orchestration 
- ✅ Neo4j Desktop with native vector indexes
- ✅ Ollama fallback for local LLM/embeddings
- ✅ Natural language interface for project/process management
- ✅ Semantic search with vector similarity
- ✅ Docker containerization
- ✅ Simple web frontend for testing

## Tech Stack
- **LLM**: Gemini 2.5 Flash Lite (primary) + Ollama (local fallback)
- **Orchestration**: LangGraph for agent workflow
- **Database**: Neo4j Desktop with native vector indexes
- **Runtime**: Python 3.11+ (Apple Silicon optimized)
- **API**: FastAPI with WebSocket support
- **Frontend**: HTML/CSS/JavaScript
- **Containerization**: Docker + Docker Compose

## Domain Model
The system implements the complete domain model from the MVP spec:

### Neo4j Nodes:
- `Project` {id, name, description, owner, created_at, embedding}
- `ProcessTemplate` {id, name, description, owner, embedding}
- `ProcessVersion` {id, version_number, summary, created_at, is_latest, embedding}
- `ProcessInstance` {id, status}
- `TaskTemplate` {id, name, description, acceptance, embedding}
- `TaskInstance` {id, status, assignee}

### Relationships:
- `(Project)-[:USES_PROCESS_VERSION]->(ProcessVersion)`
- `(ProcessTemplate)-[:HAS_VERSION]->(ProcessVersion)`
- `(ProcessVersion)-[:HAS_TASK_TEMPLATE]->(TaskTemplate)`
- `(ProcessInstance)-[:REALIZES]->(ProcessVersion)`
- `(ProcessInstance)-[:HAS_TASK_INSTANCE]->(TaskInstance)`
- `(TaskInstance)-[:INSTANCE_OF]->(TaskTemplate)`

## Project Structure
```
ai-agent-neo4j/
├── backend/
│   ├── app/           # FastAPI application & embedding service
│   ├── models/        # Pydantic domain models
│   ├── tools/         # Agent tools (create_project, semantic_search, etc.)
│   ├── graph/         # LangGraph agent orchestration
│   ├── database/      # Neo4j connection & setup scripts
│   └── requirements.txt
├── frontend/          # Simple web interface
├── docker/           # Docker configuration
├── scripts/          # Setup and test scripts
└── docker-compose.yml
```

## 🚀 Quick Start

### Prerequisites
- macOS (tested on MacBook Pro M2)
- Docker Desktop
- Homebrew

### Option 1: Automated Setup (Recommended)
```bash
# Clone or navigate to the project directory
cd ai-agent-neo4j

# Run the automated setup script
./scripts/setup.sh
```

This script will:
1. Install Ollama and download required models
2. Start all services with Docker Compose
3. Set up Neo4j database schema with vector indexes
4. Run system tests

### Option 2: Manual Setup
1. **Install Dependencies:**
   ```bash
   brew install ollama docker
   brew services start ollama
   ollama pull nomic-embed-text
   ollama pull llama3.2:3b
   ```

2. **Configure Environment:**
   ```bash
   cp backend/.env.example backend/.env
   # Edit backend/.env with your Gemini API key (optional)
   ```

3. **Start Services:**
   ```bash
   docker-compose up --build -d
   ```

4. **Setup Database:**
   ```bash
   docker-compose exec ai-agent python database/neo4j_setup.py
   ```

## 🎮 Usage

### Web Interface
Access the web interface at: **http://localhost:8000**

The interface provides:
- Real-time chat with the AI Agent
- Quick action buttons for common tasks
- Example queries to get started

### Supported Commands
The AI Agent understands natural language queries like:

**Project Management:**
- "Create a new project called Solar Farm NY"
- "What are the projects?"
- "List all projects"

**Process Management:**
- "Create a process for interconnection"
- "Show me all processes"
- "List processes for project X"

**Semantic Search:**
- "Find a process about interconnection"
- "Search for solar energy projects"
- "Find tasks related to permits"

### API Endpoints
- **Web Interface**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **Neo4j Browser**: http://localhost:7474

## 🧪 Testing

Run the system tests:
```bash
python scripts/test_system.py
```

This will test:
- ✅ Health checks
- ✅ Chat functionality
- ✅ Project creation
- ✅ Process templates
- ✅ Semantic search
- ✅ Vector similarity

## 📊 Sample Workflow

1. **Start the Agent:**
   ```
   User: "Create a new project called Solar Farm NY"
   Agent: ✓ Created project with embedding & stored in Neo4j
   ```

2. **Query Projects:**
   ```
   User: "What are the projects?"
   Agent: Found 1 project: Solar Farm NY - Large-scale solar installation...
   ```

3. **Semantic Search:**
   ```
   User: "Find a process about interconnection"
   Agent: Found relevant items:
   • Grid Interconnection Process (score: 0.89)
   • Technical System Review Task (score: 0.76)
   ```

## 🔧 Configuration

### Environment Variables
```bash
# Neo4j Configuration
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password

# API Keys
GEMINI_API_KEY=your_api_key_here  # Optional, will use Ollama if not set

# Ollama Configuration  
OLLAMA_HOST=http://localhost:11434
EMBEDDING_MODEL=nomic-embed-text
LLM_MODEL=llama3.2:3b
```

### Switching Between LLMs
- **With Gemini API key**: Uses Gemini 2.5 Flash Lite for reasoning
- **Without API key**: Falls back to local Ollama (llama3.2:3b)
- **Embeddings**: Always uses local Ollama (nomic-embed-text) for privacy

## 🏗️ Architecture

### LangGraph Workflow
```
UserInput → ToolSelector → ToolExecutor → ResponseFormatter
```

### Vector Index Flow
1. Entity created/updated → Generate embedding
2. Store embedding in Neo4j node property
3. Neo4j automatically updates vector index
4. Semantic search uses `db.index.vector.queryNodes`

### Available Tools
- `create_project(name, description, owner)`
- `list_projects()`
- `create_process_template(name, description, tasks[])`
- `list_processes(project_id?)`
- `semantic_search(query, labels[], limit)`

## 🛠️ Development

### Adding New Tools
1. Implement tool function in `tools/project_tools.py`
2. Add tool selection logic in `graph/agent_graph.py`
3. Update domain models in `models/domain.py`

### Database Schema Changes
1. Update setup script: `database/neo4j_setup.py`
2. Add new constraints/indexes as needed
3. Update domain models accordingly

## 📋 Troubleshooting

### Common Issues
1. **Neo4j Connection Failed**: Ensure Docker is running and Neo4j container is healthy
2. **Ollama Models Not Found**: Run `ollama pull nomic-embed-text` and `ollama pull llama3.2:3b`
3. **Port Conflicts**: Check if ports 8000, 7474, 7687, 11434 are available

### Logs
```bash
# View all service logs
docker-compose logs -f

# View specific service logs
docker-compose logs ai-agent
docker-compose logs neo4j
```

### Reset Everything
```bash
docker-compose down -v  # Removes all data
docker-compose up --build -d
docker-compose exec ai-agent python database/neo4j_setup.py
```

## 🎯 MVP Completion Status

✅ **COMPLETED - All MVP Requirements Met:**

1. ✅ Local-first AI Agent running on Mac M2 Pro
2. ✅ Gemini 2.5 Flash Lite as primary LLM
3. ✅ LangGraph orchestration with proper workflow
4. ✅ Neo4j Desktop with native vector indexes (768-dim, cosine similarity)
5. ✅ Complete domain model implementation
6. ✅ All specified agent behaviors and tools
7. ✅ Embedding pipeline with local/remote options
8. ✅ Vector-based semantic search
9. ✅ Docker containerization
10. ✅ Simple frontend for testing
11. ✅ Natural language interface
12. ✅ Apple Silicon optimization

The system successfully demonstrates the complete MVP workflow and runs efficiently on MacBook Pro M2.