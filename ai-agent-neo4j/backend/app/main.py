"""
FastAPI Server for AI Agent
Main application server providing REST API and WebSocket endpoints.
"""

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import uvicorn
import logging
import os
from typing import List
import json
from datetime import datetime

from graph.agent_graph import get_ai_agent
from graph.gemini_memory_agent import get_gemini_memory_agent
from tools.project_tools import get_project_tools
from models.domain import (
    CreateProjectRequest, CreateProcessTemplateRequest, SemanticSearchRequest,
    ToolResponse
)
from models.learning import CollectFeedbackRequest, UpdatePreferencesRequest
from database.connection import close_neo4j_connection

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="AI Agent with LangGraph + Neo4j",
    description="Local-first AI Agent for project and process management",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files (frontend) - serve from /frontend directory
app.mount("/static", StaticFiles(directory="/app/frontend"), name="static")

# Initialize services
ai_agent = None
gemini_memory_agent = None
project_tools = None

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global ai_agent, gemini_memory_agent, project_tools
    try:
        logger.info("Starting AI Agent services...")
        ai_agent = get_ai_agent()
        gemini_memory_agent = get_gemini_memory_agent()
        project_tools = get_project_tools()
        logger.info("✅ AI Agent services started successfully")
    except Exception as e:
        logger.error(f"❌ Failed to start services: {e}")
        raise

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down AI Agent services...")
    close_neo4j_connection()
    logger.info("✅ AI Agent services stopped")

# Root endpoint - serve frontend
@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    """Serve the frontend HTML"""
    try:
        with open("/app/frontend/index.html", "r") as f:
            return HTMLResponse(content=f.read(), status_code=200)
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Frontend not found</h1>", status_code=404)

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "services": {
            "ai_agent": ai_agent is not None,
            "gemini_memory_agent": gemini_memory_agent is not None,
            "project_tools": project_tools is not None
        }
    }

# Chat endpoint for simple interactions
@app.post("/chat")
async def chat(request: dict):
    """Simple chat endpoint"""
    try:
        message = request.get("message", "")
        if not message:
            raise HTTPException(status_code=400, detail="Message is required")
        
        response = ai_agent.process_input(message)
        return {
            "response": response,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Gemini Memory chat endpoint
@app.post("/chat/memory")
async def chat_memory(request: dict):
    """Gemini Memory endpoint with 1M token persistent context"""
    try:
        message = request.get("message", "")
        session_id = request.get("session_id", "default")
        
        if not message:
            raise HTTPException(status_code=400, detail="Message is required")
        
        # Use Gemini Memory agent if available, fallback to standard agent
        user_id = request.get("user_id", "carlos")  # Get user_id from request
        if gemini_memory_agent:
            response = gemini_memory_agent.process_input(message, session_id, user_id)
            agent_status = gemini_memory_agent.get_agent_status()
        else:
            response = ai_agent.process_input(message)
            agent_status = {"agent_type": "langgraph", "gemini_memory_available": False}
        
        return {
            "response": response,
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "agent_status": agent_status
        }
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Graph visualization endpoint
@app.get("/graph/data")
async def get_graph_data():
    """Get simple graph data for visualization"""
    try:
        from database.connection import get_neo4j_connection
        db = get_neo4j_connection()
        
        # Simple query to get nodes and their basic info
        query = """
        MATCH (n)
        RETURN n.id as id, n.name as name, labels(n)[0] as type, 
               n.description as description, n.owner as owner
        """
        
        results = db.execute_query(query)
        nodes = []
        
        for record in results:
            if record['id']:  # Only include nodes with IDs
                nodes.append({
                    'id': record['id'],
                    'name': record['name'] or record['id'],
                    'type': record['type'] or 'Unknown',
                    'description': record['description'] or '',
                    'owner': record['owner'] or ''
                })
        
        return {'nodes': nodes, 'total': len(nodes)}
        
    except Exception as e:
        logger.error(f"Graph data error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Project management endpoints
@app.post("/projects", response_model=ToolResponse)
async def create_project(request: CreateProjectRequest):
    """Create a new project"""
    try:
        return project_tools.create_project(request)
    except Exception as e:
        logger.error(f"Create project error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/projects")
async def list_projects():
    """List all projects"""
    try:
        response = project_tools.list_projects()
        if response.success:
            return {"projects": response.data}
        else:
            raise HTTPException(status_code=500, detail=response.error)
    except Exception as e:
        logger.error(f"List projects error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/processes", response_model=ToolResponse)
async def create_process_template(request: CreateProcessTemplateRequest):
    """Create a new process template"""
    try:
        return project_tools.create_process_template(request)
    except Exception as e:
        logger.error(f"Create process error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/processes")
async def list_processes(project_id: str = None):
    """List process templates"""
    try:
        response = project_tools.list_processes(project_id)
        if response.success:
            return {"processes": response.data}
        else:
            raise HTTPException(status_code=500, detail=response.error)
    except Exception as e:
        logger.error(f"List processes error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/search")
async def semantic_search(request: SemanticSearchRequest):
    """Perform semantic search"""
    try:
        response = project_tools.semantic_search(request)
        if response.success:
            return {"results": response.data}
        else:
            raise HTTPException(status_code=500, detail=response.error)
    except Exception as e:
        logger.error(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Learning and Feedback endpoints
@app.post("/feedback")
async def collect_feedback(request: dict):
    """Collect user feedback for learning"""
    try:
        user_id = request.get("user_id", "carlos")
        session_id = request.get("session_id", "default")
        feedback_type = request.get("feedback_type", "correction")
        original_request = request.get("original_request", "")
        agent_response = request.get("agent_response", "")
        user_feedback = request.get("user_feedback", "")
        suggested_improvement = request.get("suggested_improvement")
        
        if not all([original_request, agent_response, user_feedback]):
            raise HTTPException(status_code=400, detail="Missing required feedback fields")
        
        if gemini_memory_agent:
            response = gemini_memory_agent.collect_user_feedback(
                user_id, session_id, feedback_type, 
                original_request, agent_response, user_feedback, suggested_improvement
            )
            return {"response": response, "status": "feedback_collected"}
        else:
            return {"response": "Feedback collection not available", "status": "unavailable"}
            
    except Exception as e:
        logger.error(f"Feedback collection error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/learning/summary/{user_id}")
async def get_learning_summary(user_id: str):
    """Get learning summary for a user"""
    try:
        if gemini_memory_agent:
            summary = gemini_memory_agent.get_user_learning_summary(user_id)
            return {"summary": summary, "user_id": user_id}
        else:
            return {"summary": "Learning system not available", "user_id": user_id}
            
    except Exception as e:
        logger.error(f"Learning summary error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/learning/preferences")
async def update_preferences(request: dict):
    """Update user preferences"""
    try:
        user_id = request.get("user_id", "carlos")
        preferences = request.get("preferences", {})
        communication_style = request.get("communication_style")
        
        if gemini_memory_agent:
            from tools.learning_tools import get_learning_tools
            learning_tools = get_learning_tools()
            
            update_request = UpdatePreferencesRequest(
                preferences=preferences,
                communication_style=communication_style
            )
            
            result = learning_tools.update_user_preferences(user_id, update_request)
            return {"response": result.message, "success": result.success}
        else:
            return {"response": "Learning system not available", "success": False}
            
    except Exception as e:
        logger.error(f"Preferences update error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# WebSocket endpoint for real-time chat
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

manager = ConnectionManager()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)
            user_message = message_data.get("message", "")
            
            if user_message:
                # Get session and agent preference
                session_id = message_data.get("session_id", "default")
                user_id = message_data.get("user_id", "carlos")
                
                # Process with available agent (Gemini Memory with fallback)
                use_memory = message_data.get("use_memory", True)
                if gemini_memory_agent and use_memory:
                    response = gemini_memory_agent.process_input(user_message, session_id, user_id)
                    agent_status = gemini_memory_agent.get_agent_status()
                else:
                    response = ai_agent.process_input(user_message)
                    agent_status = {"agent_type": "langgraph", "gemini_memory_available": False}
                
                # Send response back
                response_data = {
                    "type": "response",
                    "message": response,
                    "session_id": session_id,
                    "agent_status": agent_status,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(json.dumps(response_data), websocket)
    
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        error_data = {
            "type": "error",
            "message": f"Error: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }
        try:
            await manager.send_personal_message(json.dumps(error_data), websocket)
        except:
            pass  # Connection might be closed
        manager.disconnect(websocket)

# Serve static files (frontend)
# app.mount("/static", StaticFiles(directory="../frontend"), name="static")

@app.get("/", response_class=HTMLResponse)
async def read_root():
    """Serve the frontend"""
    try:
        with open("frontend/index.html", "r") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="""
        <html>
            <head><title>AI Agent</title></head>
            <body>
                <h1>AI Agent Server</h1>
                <p>Frontend not found. Server is running at:</p>
                <ul>
                    <li>API: <a href="/docs">/docs</a></li>
                    <li>Health: <a href="/health">/health</a></li>
                </ul>
            </body>
        </html>
        """)

if __name__ == "__main__":
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", 8000))
    
    logger.info(f"🚀 Starting AI Agent server at http://{host}:{port}")
    uvicorn.run(app, host=host, port=port)