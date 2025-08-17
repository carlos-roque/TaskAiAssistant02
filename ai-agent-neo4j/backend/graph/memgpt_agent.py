"""
MemGPT-Enhanced AI Agent
Combines MemGPT's advanced memory management with LangGraph tool execution.
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

from memgpt import Agent, create_client
from memgpt.client.client import LocalClient
from memgpt.schemas.agent import CreateAgentRequest
from memgpt.schemas.message import Message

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
        
        # Initialize MemGPT client
        self.client = None
        self.agent = None
        self._initialize_memgpt()
        
    def _initialize_memgpt(self):
        """Initialize MemGPT agent with AI workflow tools"""
        try:
            # Create MemGPT client
            self.client = create_client()
            
            # Define agent configuration
            agent_config = {
                "name": "ai_workflow_agent",
                "preset": "memgpt_chat",
                "persona": """You are an AI Agent specialized in project and process management. 
                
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
                
Memory usage:
- Core memory: Current workflow state, user context
- Archival memory: Past conversations, learned patterns
                
Always be helpful, context-aware, and maintain conversation continuity.""",
                "human": "Carlos is a renewable energy project manager working on solar and wind farms. He prefers step-by-step guidance and detailed explanations.",
                "system": """You have access to the following tools via function calls:

1. create_project(name, description, owner) - Create new projects
2. list_projects() - List all projects  
3. create_process_template(name, description, owner, tasks) - Create process templates
4. list_processes() - List process templates
5. semantic_search(query, labels, limit) - Search knowledge graph
6. get_process_details(process_id) - Get process with tasks
7. update_task(process_id, task_id, updates) - Update task in process

When users request workflow operations:
1. Determine the appropriate tool to use
2. Gather required information from user if needed  
3. Execute the tool call
4. Store results in memory for future reference
5. Guide user through next steps if part of larger workflow

Remember workflow state in core memory:
- current_workflow: type of operation in progress
- workflow_step: current step in multi-step process
- context_data: relevant IDs, objects, user preferences"""
            }
            
            # Create agent
            request = CreateAgentRequest(
                name=agent_config["name"],
                description="AI Agent for project and process workflow management"
            )
            
            # Try to get existing agent or create new one
            try:
                agents = self.client.list_agents()
                existing_agent = next(
                    (a for a in agents if a.name == agent_config["name"]), 
                    None
                )
                if existing_agent:
                    self.agent = existing_agent
                    logger.info(f"Using existing MemGPT agent: {self.agent.id}")
                else:
                    self.agent = self.client.create_agent(request)
                    logger.info(f"Created new MemGPT agent: {self.agent.id}")
                    
            except Exception as e:
                logger.error(f"Error with agent creation: {e}")
                # Fallback: create client without specific agent
                self.client = create_client()
                
        except Exception as e:
            logger.error(f"Failed to initialize MemGPT: {e}")
            self.client = None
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
            if not self.client or not self.agent:
                # Fallback to simple processing if MemGPT not available
                return self._fallback_processing(user_input)
            
            # Send message to MemGPT agent
            response = self.client.user_message(
                agent_id=self.agent.id,
                message=user_input
            )
            
            # Process any tool calls in the response
            tool_results = []
            for message in response.messages:
                if hasattr(message, 'tool_calls') and message.tool_calls:
                    for tool_call in message.tool_calls:
                        result = self._execute_tool_call(
                            tool_call.function.name,
                            json.loads(tool_call.function.arguments)
                        )
                        tool_results.append(result)
                        
                        # Send tool result back to MemGPT
                        self.client.user_message(
                            agent_id=self.agent.id,
                            message=f"Tool {tool_call.function.name} result: {result.message}"
                        )
            
            # Get final response from MemGPT
            final_response = response.messages[-1].text if response.messages else "I'm processing your request..."
            
            return final_response
            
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
        if not self.client or not self.agent:
            return {"status": "fallback_mode", "memgpt_available": False}
        
        try:
            # Get agent memory
            memory = self.client.get_agent_memory(self.agent.id)
            return {
                "status": "active",
                "memgpt_available": True,
                "agent_id": self.agent.id,
                "memory_available": bool(memory)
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