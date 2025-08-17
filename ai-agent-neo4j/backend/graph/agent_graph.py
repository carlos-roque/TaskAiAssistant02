"""
LangGraph Agent Orchestration
Implements the main agent workflow using LangGraph for state management and tool execution.
"""

import os
from typing import TypedDict, List, Dict, Any, Optional
from datetime import datetime
import logging

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
import ollama
from dotenv import load_dotenv

from tools.project_tools import get_project_tools
from models.domain import (
    CreateProjectRequest, CreateProcessTemplateRequest, 
    SemanticSearchRequest, ToolResponse
)

load_dotenv()

logger = logging.getLogger(__name__)

# Agent State
class AgentState(TypedDict):
    messages: List[Dict[str, Any]]
    user_input: str
    tool_calls: List[Dict[str, Any]]
    tool_results: List[Dict[str, Any]]
    response: str
    context: Dict[str, Any]

class AIAgent:
    def __init__(self):
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        self.ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.llm_model = os.getenv("LLM_MODEL", "llama3.2:3b")
        
        # Initialize LLM
        if self.gemini_api_key and self.gemini_api_key != "your_gemini_api_key_here":
            self.llm = ChatGoogleGenerativeAI(
                model=self.gemini_model,
                google_api_key=self.gemini_api_key,
                temperature=0.1
            )
            self.use_gemini = True
            logger.info("Using Gemini for LLM")
        else:
            self.use_gemini = False
            logger.info("Using Ollama for LLM")
        
        # Initialize tools
        self.project_tools = get_project_tools()
        
        # Build the graph
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow"""
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("user_input", self.parse_user_input)
        workflow.add_node("tool_selector", self.select_tools)
        workflow.add_node("tool_executor", self.execute_tools)
        workflow.add_node("response_formatter", self.format_response)
        
        # Add edges
        workflow.set_entry_point("user_input")
        workflow.add_edge("user_input", "tool_selector")
        workflow.add_edge("tool_selector", "tool_executor")
        workflow.add_edge("tool_executor", "response_formatter")
        workflow.add_edge("response_formatter", END)
        
        return workflow.compile()
    
    def _call_llm(self, messages: List[Dict[str, Any]]) -> str:
        """Call the appropriate LLM"""
        try:
            if self.use_gemini:
                # Convert to LangChain messages
                langchain_messages = []
                for msg in messages:
                    if msg["role"] == "user":
                        langchain_messages.append(HumanMessage(content=msg["content"]))
                    elif msg["role"] == "assistant":
                        langchain_messages.append(AIMessage(content=msg["content"]))
                    elif msg["role"] == "system":
                        langchain_messages.append(SystemMessage(content=msg["content"]))
                
                response = self.llm.invoke(langchain_messages)
                return response.content
            else:
                # Use Ollama
                response = ollama.chat(
                    model=self.llm_model,
                    messages=messages
                )
                return response['message']['content']
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            return "I'm sorry, I'm having trouble processing your request right now."
    
    def parse_user_input(self, state: AgentState) -> AgentState:
        """Parse and understand user input"""
        user_input = state["user_input"]
        
        # System prompt for understanding user intent
        system_prompt = """You are an AI agent that helps manage projects and processes. 
        Your job is to understand what the user wants to do and identify the appropriate action.

        Available actions:
        1. create_project - Create a new project
        2. list_projects - List all projects  
        3. create_process_template - Create a new process template with tasks
        4. list_processes - List process templates
        5. attach_process_to_project - Attach a process to a project
        6. semantic_search - Search for projects/processes using natural language

        Analyze the user input and determine:
        1. What action they want to perform
        2. What parameters are needed
        3. If you need to ask for more information

        Respond with your analysis and the recommended action."""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input}
        ]
        
        analysis = self._call_llm(messages)
        
        state["messages"] = messages
        state["context"] = {"analysis": analysis}
        
        return state
    
    def select_tools(self, state: AgentState) -> AgentState:
        """Select which tools to call based on user input analysis"""
        user_input = state["user_input"].lower()
        analysis = state["context"].get("analysis", "")
        
        tool_calls = []
        
        # Simple intent recognition (can be enhanced with more sophisticated NLP)
        if any(phrase in user_input for phrase in ["create project", "new project", "add project", "project named", "project name:"]):
            # Need to extract project details
            tool_calls.append({
                "tool": "create_project",
                "status": "needs_info",
                "required": ["name", "description", "owner"]
            })
        
        elif any(phrase in user_input for phrase in ["list projects", "show projects", "what projects"]):
            tool_calls.append({
                "tool": "list_projects",
                "status": "ready"
            })
        
        elif any(phrase in user_input for phrase in ["create process", "new process", "add process", "process for", "create a process"]):
            tool_calls.append({
                "tool": "create_process_template",
                "status": "needs_info",
                "required": ["name", "description", "owner", "tasks"]
            })
        
        elif any(phrase in user_input for phrase in ["list processes", "show processes", "what processes"]):
            tool_calls.append({
                "tool": "list_processes", 
                "status": "ready"
            })
        
        elif any(phrase in user_input for phrase in ["find", "search", "look for"]):
            # Extract search query
            search_query = user_input
            tool_calls.append({
                "tool": "semantic_search",
                "status": "ready",
                "parameters": {
                    "query": search_query,
                    "labels": ["Project", "ProcessTemplate", "TaskTemplate"],
                    "limit": 5
                }
            })
        
        else:
            # Default to search if unclear
            tool_calls.append({
                "tool": "semantic_search",
                "status": "ready", 
                "parameters": {
                    "query": user_input,
                    "labels": ["Project", "ProcessTemplate", "TaskTemplate"],
                    "limit": 5
                }
            })
        
        state["tool_calls"] = tool_calls
        return state
    
    def execute_tools(self, state: AgentState) -> AgentState:
        """Execute the selected tools"""
        tool_results = []
        
        for tool_call in state["tool_calls"]:
            tool_name = tool_call["tool"]
            status = tool_call["status"]
            
            if status == "needs_info":
                # For demo purposes, provide example data
                if tool_name == "create_project":
                    # Extract project info from user input (simplified)
                    result = self._extract_project_info(state["user_input"])
                elif tool_name == "create_process_template":
                    result = self._extract_process_info(state["user_input"])
                else:
                    result = ToolResponse(
                        success=False,
                        message="Need more information to proceed",
                        error="Insufficient parameters"
                    )
            else:
                # Execute the tool
                try:
                    if tool_name == "list_projects":
                        result = self.project_tools.list_projects()
                    elif tool_name == "list_processes":
                        result = self.project_tools.list_processes()
                    elif tool_name == "semantic_search":
                        params = tool_call.get("parameters", {})
                        request = SemanticSearchRequest(**params)
                        result = self.project_tools.semantic_search(request)
                    else:
                        result = ToolResponse(
                            success=False,
                            message=f"Unknown tool: {tool_name}",
                            error="Tool not implemented"
                        )
                except Exception as e:
                    result = ToolResponse(
                        success=False,
                        message=f"Tool execution failed: {tool_name}",
                        error=str(e)
                    )
            
            tool_results.append({
                "tool": tool_name,
                "result": result
            })
        
        state["tool_results"] = tool_results
        return state
    
    def _extract_project_info(self, user_input: str) -> ToolResponse:
        """Extract project information from user input"""
        # Use LLM to extract structured project information
        extraction_prompt = f"""
        Extract project information from this user input: "{user_input}"
        
        Look for:
        - Project name
        - Description
        - Owner
        
        The user might provide information like:
        "create project named X, description Y, owner Z"
        "project name: X, description: Y, owner: Z"
        "new project X with description Y for owner Z"
        
        If all three pieces of information are found, respond with:
        CREATE|name|description|owner
        
        If information is missing, respond with:
        ERROR|Missing information: specify what's missing
        
        Examples:
        - "create project Spencer, description: 5MW solar, owner: Carlos" -> CREATE|Spencer|5MW solar|Carlos
        - "new project test" -> ERROR|Missing description and owner
        """
        
        messages = [
            {"role": "system", "content": "You are a precise information extractor. Follow the format exactly."},
            {"role": "user", "content": extraction_prompt}
        ]
        
        extraction_result = self._call_llm(messages)
        
        if extraction_result.startswith("CREATE|"):
            parts = extraction_result.split("|")
            if len(parts) == 4:
                _, name, description, owner = parts
                request = CreateProjectRequest(
                    name=name.strip(),
                    description=description.strip(),
                    owner=owner.strip()
                )
                return self.project_tools.create_project(request)
        
        # If extraction failed or format was wrong
        return ToolResponse(
            success=False,
            message="Please provide project name, description, and owner",
            error="Incomplete project information"
        )
    
    def _extract_process_info(self, user_input: str) -> ToolResponse:
        """Extract process template information from user input"""
        # Use LLM to generate a process template based on the request
        generation_prompt = f"""
        Create a process template based on this user request: "{user_input}"
        
        Generate a structured process with:
        1. A descriptive name
        2. A clear description
        3. A logical owner (can be inferred from context)
        4. 3-5 relevant tasks with acceptance criteria
        
        Respond in this exact format:
        PROCESS|name|description|owner
        TASK|task_name|task_description|acceptance_criteria
        TASK|task_name|task_description|acceptance_criteria
        TASK|task_name|task_description|acceptance_criteria
        
        Example for "create process for interconnection":
        PROCESS|Grid Interconnection Process|Standard process for connecting renewable energy projects to the electrical grid|grid-operations
        TASK|Submit Application|Complete and submit the formal application for grid interconnection|Application submitted and acknowledged by utility company
        TASK|Technical Review|Conduct technical analysis of the proposed interconnection|Technical review completed and approved by engineering team
        TASK|System Testing|Perform interconnection testing and validation|All tests passed and system certified for operation
        """
        
        messages = [
            {"role": "system", "content": "You are a process design expert. Create well-structured processes with clear tasks."},
            {"role": "user", "content": generation_prompt}
        ]
        
        generation_result = self._call_llm(messages)
        
        # Parse the response
        lines = generation_result.strip().split('\n')
        process_info = None
        tasks = []
        
        for line in lines:
            if line.startswith("PROCESS|"):
                parts = line.split("|")
                if len(parts) == 4:
                    _, name, description, owner = parts
                    process_info = {
                        "name": name.strip(),
                        "description": description.strip(),
                        "owner": owner.strip()
                    }
            elif line.startswith("TASK|"):
                parts = line.split("|")
                if len(parts) == 4:
                    _, task_name, task_desc, acceptance = parts
                    tasks.append({
                        "name": task_name.strip(),
                        "description": task_desc.strip(),
                        "acceptance": acceptance.strip()
                    })
        
        if process_info and tasks:
            request = CreateProcessTemplateRequest(
                name=process_info["name"],
                description=process_info["description"],
                owner=process_info["owner"],
                tasks=tasks
            )
            return self.project_tools.create_process_template(request)
        else:
            return ToolResponse(
                success=False,
                message="Please provide more specific process requirements",
                error="Could not generate process template from input"
            )
    
    def format_response(self, state: AgentState) -> AgentState:
        """Format the final response to the user"""
        tool_results = state["tool_results"]
        user_input = state["user_input"]
        
        # Build response based on tool results
        response_parts = []
        
        for tool_result in tool_results:
            tool_name = tool_result["tool"]
            result = tool_result["result"]
            
            if result.success:
                if tool_name == "list_projects":
                    if result.data:
                        response_parts.append(f"Found {len(result.data)} projects:")
                        for project in result.data:
                            response_parts.append(f"• {project.name} - {project.description}")
                    else:
                        response_parts.append("No projects found.")
                
                elif tool_name == "list_processes":
                    if result.data:
                        response_parts.append(f"Found {len(result.data)} process templates:")
                        for process in result.data:
                            response_parts.append(f"• {process.name} - {process.description}")
                    else:
                        response_parts.append("No process templates found.")
                
                elif tool_name == "semantic_search":
                    if result.data:
                        response_parts.append(f"Found {len(result.data)} relevant items:")
                        for item in result.data:
                            response_parts.append(f"• {item.name} ({item.label}) - {item.description} (score: {item.score:.3f})")
                    else:
                        response_parts.append("No relevant items found.")
                
                else:
                    response_parts.append(result.message)
            else:
                response_parts.append(f"Error: {result.message}")
        
        if not response_parts:
            response_parts.append("I'm not sure how to help with that. Try asking me to create a project, list projects, or search for something.")
        
        state["response"] = "\n".join(response_parts)
        return state
    
    def process_input(self, user_input: str) -> str:
        """Process user input and return response"""
        try:
            initial_state = AgentState(
                messages=[],
                user_input=user_input,
                tool_calls=[],
                tool_results=[],
                response="",
                context={}
            )
            
            # Run the graph
            final_state = self.graph.invoke(initial_state)
            return final_state["response"]
            
        except Exception as e:
            logger.error(f"Agent processing failed: {e}")
            return f"I'm sorry, I encountered an error while processing your request: {str(e)}"

# Global agent instance
ai_agent: Optional[AIAgent] = None

def get_ai_agent() -> AIAgent:
    """Get or create AI agent singleton"""
    global ai_agent
    if ai_agent is None:
        ai_agent = AIAgent()
    return ai_agent