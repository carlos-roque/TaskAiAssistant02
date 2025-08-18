# Local AI Agent with LangGraph + Neo4j Native Vectors

A local-first AI Agent for Mac M2 Pro that demonstrates the MVP requirements:

🎯 **MVP Features Implemented:**
- ✅ Gemini 2.5 Flash Lite (primary reasoning LLM)
- ✅ LangGraph orchestration 
- ✅ Neo4j Desktop with native vector indexes
- ✅ Ollama fallback for local LLM/embeddings
- ✅ Natural language interface for project/process management
- ✅ Semantic search with vector similarity
- ✅ **Multi-layer learning system with persistent memory**
- ✅ **User preference learning and behavioral adaptation**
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

**Business Domain:**
- `Project` {id, name, description, owner, created_at, embedding}
- `ProcessTemplate` {id, name, description, owner, embedding}
- `ProcessVersion` {id, version_number, summary, created_at, is_latest, embedding}
- `ProcessInstance` {id, status}
- `TaskTemplate` {id, name, description, acceptance, embedding}
- `TaskInstance` {id, status, assignee}

**Learning System:**
- `UserProfile` {user_id, name, role, preferences, communication_style}
- `UserFeedback` {id, user_id, feedback_type, original_request, agent_response, embedding}
- `LearningPattern` {id, user_id, pattern_type, confidence_score, frequency, examples}

### Relationships:

**Business Domain:**
- `(Project)-[:USES_PROCESS_VERSION]->(ProcessVersion)`
- `(ProcessTemplate)-[:HAS_VERSION]->(ProcessVersion)`
- `(ProcessVersion)-[:HAS_TASK_TEMPLATE]->(TaskTemplate)`
- `(ProcessInstance)-[:REALIZES]->(ProcessVersion)`
- `(ProcessInstance)-[:HAS_TASK_INSTANCE]->(TaskInstance)`
- `(TaskInstance)-[:INSTANCE_OF]->(TaskTemplate)`

**Learning System:**
- `(UserProfile)-[:PROVIDED_FEEDBACK]->(UserFeedback)`
- `(UserProfile)-[:HAS_LEARNING_PATTERN]->(LearningPattern)`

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
Access the web interface at: **http://localhost:8001**

The interface provides:
- Real-time chat with the AI Agent
- Quick action buttons for common tasks
- Example queries to get started
- Learning capabilities with feedback collection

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

**Learning & Feedback:**
- "What have you learned about my preferences?"
- "I prefer project names with capacity in MW"
- "When I ask to create a process, use standard templates immediately"
- "Show me the learning summary for my user profile"

### API Endpoints
- **Web Interface**: http://localhost:8001
- **API Documentation**: http://localhost:8001/docs
- **Health Check**: http://localhost:8001/health
- **Neo4j Browser**: http://localhost:7474

**Learning System APIs:**
- **Memory Chat**: `POST /chat/memory` - Chat with persistent memory and learning
- **Feedback Collection**: `POST /feedback` - Provide feedback for learning improvement
- **Learning Summary**: `GET /learning/summary/{user_id}` - View learned patterns
- **Update Preferences**: `POST /learning/preferences` - Update user preferences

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

### 🧠 Multi-Layer Learning System

The AI Agent implements a sophisticated **3-layer learning architecture** that enables persistent memory, user preference learning, and behavioral adaptation:

#### **Layer 1: Conversation Memory (Gemini 1M Token Context)**
- **Purpose**: Maintains conversation flow and short-term context
- **Implementation**: Gemini 2.5 Flash's native 1M token context window
- **Storage**: Session-based in `/tmp/gemini_sessions.json`
- **Features**:
  - Persistent conversations across sessions
  - Context truncation at 800K tokens while preserving continuity
  - Natural conversation flow with memory of previous exchanges

#### **Layer 2: Structured Learning (Neo4j Graph Database)**
- **Purpose**: Long-term user behavior analysis and pattern recognition
- **Nodes**: `UserProfile`, `UserFeedback`, `LearningPattern`
- **Features**:
  - User preference storage (communication style, default values, workflow preferences)
  - Feedback collection with vector embeddings for semantic similarity
  - Pattern recognition with confidence scoring (0.5 → 0.7 → 0.9 based on frequency)
  - Learning pattern types: naming conventions, detail preferences, process workflows

#### **Layer 3: Adaptive Behavior (Real-time Pattern Application)**
- **Purpose**: Apply learned patterns to enhance responses
- **Implementation**: Context injection into LLM calls
- **Features**:
  - Real-time user profile application
  - Communication style adaptation
  - Workflow preference guidance
  - Confidence-based pattern suggestions

#### **Learning Data Flow**
```
User Input → Intent Analysis → Tool Execution → Learning Collection → Adaptive Response
     ↓              ↓               ↓                ↓                    ↓
   Gemini         Gemini         Neo4j          Neo4j Graph         Gemini + Context
  Analysis       Extraction     Database       + Embeddings         + Patterns
```

**Example Learning Progression:**
1. **First Interaction**: User creates project → Basic response
2. **Feedback**: "I prefer project names with capacity and location"
3. **Pattern Creation**: `project_naming_convention` pattern with confidence 0.5
4. **Pattern Recognition**: After 3 similar feedbacks → confidence 0.9
5. **Adaptive Response**: AI automatically suggests naming conventions for new projects

#### **Learning Triggers and Pattern Types**

**Naming Conventions** (`project_naming_convention`):
- Triggered by feedback containing "name", "naming", "called"
- Examples: "Solar Farm Texas 500MW", "Wind Project Montana 200MW"
- Applied during project/process creation

**Communication Style** (`detail_level`):
- Triggered by "more detail", "too much detail", "simpler"
- Values: "brief", "detailed", "comprehensive"
- Applied to response generation

**Process Preferences** (`process_preference`):
- Triggered by feedback about workflow steps
- Examples: "step-by-step", "overview first", "immediate creation"
- Applied during process template creation

**Usage Examples:**
```bash
# View user learning summary
curl -X GET "http://localhost:8001/learning/summary/carlos"

# Provide feedback for learning
curl -X POST "http://localhost:8001/feedback" -d '{
  "user_id": "carlos",
  "feedback_type": "correction",
  "original_request": "create solar project",
  "agent_response": "Created project...",
  "user_feedback": "Include capacity in project names",
  "suggested_improvement": "Solar Farm Arizona 50MW"
}'
```

The learning system creates a **personalized AI assistant** that adapts to individual user preferences while maintaining context across conversations, enabling natural workflow evolution and improved user experience over time.

## 📊 GPU Usage and Data Flow

### Summary: GPU Usage in AI Agent
Primary GPU Workloads:

1. **LLM Processing (Gemini Cloud GPU)**
   - Intent analysis
   - Information extraction
   - Process generation
2. **Embedding Generation (Most GPU-intensive)**
   - Text → 768D vectors
   - Both Gemini (cloud) and Ollama (local M2 Pro GPU)
3. **Vector Search (Neo4j with GPU acceleration)**
   - Cosine similarity computation
   - Real-time semantic search

Key Architecture Benefits:

- Hybrid GPU: Cloud (Gemini) + Local (Apple Silicon)
- Fallback System: Automatic switching if cloud unavailable
- Vector Database: GPU-accelerated similarity search
- Real-time Processing: WebSocket + GPU for live responses

The M2 Pro GPU is primarily used for local embedding generation via Ollama when Gemini is unavailable, while most heavy GPU processing happens in Google's cloud infrastructure for optimal performance and scalability.

### Detailed GPU Usage Points

**GPU Point 1: Intent Analysis**
- **Location**: `agent_graph.py:parse_user_input()`
- **Model**: Gemini 2.5 Flash Lite
- **GPU Type**: Google Cloud TPU/GPU
- **Process**: Natural language understanding

**GPU Point 2: Information Extraction**
- **Location**: `agent_graph.py:_extract_project_info()` / `_extract_process_info()`
- **Model**: Gemini 2.5 Flash Lite
- **GPU Type**: Google Cloud TPU/GPU
- **Process**: Structured data extraction from natural language

**GPU Point 3: Embedding Generation ⚡ [MOST INTENSIVE]**
- **Location**: `app/embedding.py:embed_entity_text()`
- **Models**:
  - Primary: Gemini Text Embeddings (cloud GPU)
  - Fallback: Ollama nomic-embed-text (local Apple Silicon GPU)
- **Process**: Convert text to 768-dimensional vectors
- **Frequency**: Every project/process creation + every search

**GPU Point 4: Vector Similarity Search**
- **Location**: Neo4j database vector indexes
- **GPU Type**:
  - Cloud: Neo4j AuraDB (cloud GPU acceleration)
  - Local: Neo4j Desktop (CPU/limited GPU)
- **Process**: Cosine similarity computation across vector space

### Data Flow Example: "Create project Spencer"
1. **User Input**: "create project Spencer, description: 5MW, owner: Carlos"
   ↓
2. **[GPU] Intent Analysis (Gemini)**: "User wants to create project"
   ↓
3. **Tool Selection**: `select_tools()` → "create_project"
   ↓
4. **[GPU] Information Extraction (Gemini)**:
   `"CREATE|Spencer|5MW|Carlos"`
   ↓
5. **[GPU] Embedding Generation (Gemini/Ollama)**:
   `"Spencer 5MW"` → `[0.1, -0.3, 0.8, ...]` (768 dimensions)
   ↓
6. **Neo4j Write**: Store project + embedding vector
   ↓
7. **Response**: "Successfully created project 'Spencer'"

### Data Flow Example: "Find solar projects"
1. **User Input**: "find solar projects"
   ↓
2. **[GPU] Intent Analysis (Gemini)**: "User wants to search"
   ↓
3. **Tool Selection**: `select_tools()` → "semantic_search"
   ↓
4. **[GPU] Query Embedding (Gemini/Ollama)**:
   `"find solar projects"` → `[0.2, -0.1, 0.9, ...]` (768 dimensions)
   ↓
5. **[GPU-Accelerated] Neo4j Vector Search**:
   Cosine similarity across all project embeddings
   ↓
6. **Results**: Top 5 similar projects with similarity scores
   ↓
7. **Response**: "Found 5 relevant items: • Solar Farm Texas (score: 0.798)..."

### GPU Performance Characteristics

**Cloud GPU (Gemini)**
- **Latency**: ~200-500ms per call
- **Throughput**: High parallel processing
- **Cost**: Pay-per-API-call
- **Availability**: 99.9% uptime

**Local GPU (Ollama + Apple Silicon)**
- **Latency**: ~100-300ms per call
- **Throughput**: Limited by local hardware
- **Cost**: No ongoing cost
- **Availability**: Always available offline

### GPU Optimization Points

**Embedding Caching (Not implemented but recommended)**
```python
# Potential optimization
@lru_cache(maxsize=1000)
def cached_embedding(text: str) -> List[float]:
    return self.generate_embedding(text)
```

**Batch Processing (Not implemented but recommended)**
```python
# Process multiple texts in single GPU call
def batch_embed(texts: List[str]) -> List[List[float]]:
    return self.embedding_model.embed_batch(texts)
```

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
3. **Port Conflicts**: Check if ports 8001, 7474, 7687, 11434 are available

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

✅ **COMPLETED - All MVP Requirements Met + Advanced Learning:**

**Core MVP Features:**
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

**Advanced Learning Features:**
13. ✅ **Multi-layer learning system** with 3-tier architecture
14. ✅ **Persistent memory** via Gemini 1M token context + Neo4j storage
15. ✅ **User preference learning** with pattern recognition and confidence scoring
16. ✅ **Behavioral adaptation** based on feedback and usage patterns
17. ✅ **Learning APIs** for feedback collection and pattern viewing
18. ✅ **Context-aware responses** that improve over time

The system successfully demonstrates the complete MVP workflow with **personalized AI learning capabilities** and runs efficiently on MacBook Pro M2, creating a truly adaptive enterprise AI assistant.