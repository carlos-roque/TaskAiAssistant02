"""
MemGPT-Enhanced AI Agent
Combines MemGPT's advanced memory management with LangGraph tool execution.
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

logger = logging.getLogger(__name__)

try:
    # Import for MemGPT v0.2.4
    from memgpt.agent import Agent
    from memgpt.config import MemGPTConfig
    from memgpt.persistence_manager import LocalStateManager
    from memgpt.memory import ChatMemory
    import memgpt.system as system
    import memgpt.utils as utils
    
    MEMGPT_AVAILABLE = True
    logger.info("MemGPT v0.2.4 successfully imported")
except ImportError as e:
    logger.warning(f"MemGPT not available: {e}")
    MEMGPT_AVAILABLE = False
    # Dummy classes for fallback
    class Agent:
        pass
    class MemGPTConfig:
        pass

from tools.project_tools import get_project_tools
from models.domain import (
    CreateProjectRequest, CreateProcessTemplateRequest, 
    SemanticSearchRequest, ToolResponse
)

logger = logging.getLogger(__name__)

class MemGPTAIAgent:
    def __init__(self):
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        self.project_tools = get_project_tools()
        
        # Initialize MemGPT agent
        self.agent = None
        self.persistence_manager = None
        self._initialize_memgpt()
        
    def _initialize_memgpt(self):
        """Initialize MemGPT agent with AI workflow tools"""
        if not MEMGPT_AVAILABLE:
            logger.warning("MemGPT not available, using fallback mode")
            self.agent = None
            return
            
        try:
            # Initialize MemGPT v0.2.4 agent
            from memgpt.presets.presets import add_default_tools
            
            # Create persistence manager
            self.persistence_manager = LocalStateManager()
            
            # Set up memory
            persona = """You are an AI Agent specialized in project and process management. 

Your role:
- Help users manage projects, processes, and tasks  
- Maintain workflow state across conversations
- Guide users through multi-step operations
- Remember user preferences and context

Key workflows you orchestrate:
1. Project creation and management
2. Process template creation and editing  
3. Task management within processes
4. Semantic search across knowledge graph

Always be helpful, context-aware, and maintain conversation continuity."""

            human = "Carlos is a renewable energy project manager working on solar and wind farms. He prefers step-by-step guidance and detailed explanations."

            # Create agent
            self.agent = Agent(
                interface=None,  # We'll handle interface ourselves
                agent_state=None,  # Will be created automatically
                user_id="carlos",
                persona=persona,
                human=human,
                preset="memgpt_chat"
            )
            
            logger.info("MemGPT v0.2.4 agent initialized successfully")
                
        except Exception as e:
            logger.error(f"Failed to initialize MemGPT: {e}")
            self.agent = None
    
    def _execute_tool_call(self, tool_name: str, parameters: Dict[str, Any]) -> ToolResponse:
        """Execute tool calls through LangGraph system"""
        try:
            if tool_name == "create_project":
                request = CreateProjectRequest(**parameters)
                return self.project_tools.create_project(request)
                
            elif tool_name == "list_projects":
                return self.project_tools.list_projects()
                
            elif tool_name == "create_process_template":
                request = CreateProcessTemplateRequest(**parameters)
                return self.project_tools.create_process_template(request)
                
            elif tool_name == "list_processes":
                project_id = parameters.get("project_id")
                return self.project_tools.list_processes(project_id)
                
            elif tool_name == "semantic_search":
                request = SemanticSearchRequest(**parameters)
                return self.project_tools.semantic_search(request)
                
            else:
                return ToolResponse(
                    success=False,
                    message=f"Unknown tool: {tool_name}",
                    error="Tool not implemented"
                )
                
        except Exception as e:
            logger.error(f"Tool execution failed: {e}")
            return ToolResponse(
                success=False,
                message=f"Tool execution failed: {tool_name}",
                error=str(e)
            )
    
    def process_input(self, user_input: str, session_id: str = None) -> str:
        """Process user input with MemGPT memory management"""
        try:
            if not self.agent:
                # Fallback to simple processing if MemGPT not available
                return self._fallback_processing(user_input)
            
            # Process message with MemGPT v0.2.4 agent
            response_messages = self.agent.step(user_input)
            
            # Extract the assistant's response
            if response_messages:
                # Get the last assistant message
                for msg in reversed(response_messages):
                    if hasattr(msg, 'role') and msg.role == 'assistant':
                        return msg.text
                    elif hasattr(msg, 'text'):
                        return msg.text
                
                # Fallback to last message
                last_msg = response_messages[-1]
                if hasattr(last_msg, 'text'):
                    return last_msg.text
                else:
                    return str(last_msg)
            
            return "I'm processing your request..."
            
        except Exception as e:
            logger.error(f"MemGPT processing failed: {e}")
            return self._fallback_processing(user_input)
    
    def _fallback_processing(self, user_input: str) -> str:
        """Fallback processing without MemGPT"""
        # Simple keyword-based processing as fallback
        user_input_lower = user_input.lower()
        
        if any(phrase in user_input_lower for phrase in ["create project", "new project"]):
            return "I can help you create a project. Please provide: project name, description, and owner."
        
        elif any(phrase in user_input_lower for phrase in ["list projects", "show projects"]):
            result = self.project_tools.list_projects()
            if result.success and result.data:
                projects = [f"• {p.name} - {p.description}" for p in result.data]
                return f"Found {len(result.data)} projects:\n" + "\n".join(projects)
            return "No projects found."
        
        elif any(phrase in user_input_lower for phrase in ["create process", "new process"]):
            return "I can help you create a process template. Please provide: process name, description, owner, and tasks."
        
        else:
            # Default to semantic search
            request = SemanticSearchRequest(
                query=user_input,
                labels=["Project", "ProcessTemplate", "TaskTemplate"],
                limit=5
            )
            result = self.project_tools.semantic_search(request)
            if result.success and result.data:
                items = [f"• {item.name} ({item.label}) - {item.description} (score: {item.score:.3f})" 
                        for item in result.data]
                return f"Found {len(result.data)} relevant items:\n" + "\n".join(items)
            return "No relevant items found."
    
    def get_agent_status(self) -> Dict[str, Any]:
        """Get agent status and memory info"""
        if not self.agent:
            return {"status": "fallback_mode", "memgpt_available": False}
        
        try:
            return {
                "status": "active",
                "memgpt_available": True,
                "agent_type": "memgpt_v0.2.4",
                "memory_available": hasattr(self.agent, 'memory') and self.agent.memory is not None
            }
        except Exception as e:
            return {"status": "error", "error": str(e), "memgpt_available": False}

# Global MemGPT agent instance
memgpt_agent: Optional[MemGPTAIAgent] = None

def get_memgpt_agent() -> MemGPTAIAgent:
    """Get or create MemGPT AI agent singleton"""
    global memgpt_agent
    if memgpt_agent is None:
        memgpt_agent = MemGPTAIAgent()
    return memgpt_agent