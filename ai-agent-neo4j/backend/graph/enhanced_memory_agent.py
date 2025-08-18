"""
Enhanced Gemini Memory Agent with Smart Tool Discovery
Uses graph-based tool discovery for better tool selection and dependency management.
"""

import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from services.tool_discovery_service import get_tool_discovery_service
from models.tool_graph import ToolSearchRequest, ToolCategory, ToolComplexity
from tools.project_tools import get_project_tools
from tools.learning_tools import get_learning_tools
from tools.dynamic_tool_generator import get_dynamic_tool_generator

logger = logging.getLogger(__name__)

class EnhancedMemoryAgent:
    """Enhanced memory agent with intelligent tool discovery"""
    
    def __init__(self):
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        self.tool_discovery = get_tool_discovery_service()
        self.project_tools = get_project_tools()
        self.learning_tools = get_learning_tools()
        self.dynamic_tool_generator = get_dynamic_tool_generator()
        
        # Initialize Gemini
        if self.gemini_api_key and self.gemini_api_key != "your_gemini_api_key_here":
            self.llm = ChatGoogleGenerativeAI(
                model="gemini-2.5-flash",
                google_api_key=self.gemini_api_key,
                temperature=0.1
            )
            self.available = True
            logger.info("Enhanced Memory Agent initialized with intelligent tool discovery")
        else:
            self.llm = None
            self.available = False
            logger.warning("Gemini API key not available, enhanced agent disabled")
        
        # Session storage
        self.sessions: Dict[str, List[Dict[str, Any]]] = {}
        self.session_file = "/tmp/enhanced_sessions.json"
        self._load_sessions()
    
    def _load_sessions(self):
        """Load existing sessions from storage"""
        try:
            if os.path.exists(self.session_file):
                with open(self.session_file, 'r') as f:
                    data = json.load(f)
                    for session_id, messages in data.items():
                        self.sessions[session_id] = []
                        for msg in messages:
                            if msg['type'] == 'system':
                                self.sessions[session_id].append(SystemMessage(content=msg['content']))
                            elif msg['type'] == 'human':
                                self.sessions[session_id].append(HumanMessage(content=msg['content']))
                            elif msg['type'] == 'ai':
                                self.sessions[session_id].append(AIMessage(content=msg['content']))
                logger.info(f"Loaded {len(self.sessions)} enhanced sessions")
        except Exception as e:
            logger.warning(f"Could not load enhanced sessions: {e}")
            self.sessions = {}
    
    def _save_sessions(self):
        """Save sessions to persistent storage"""
        try:
            serializable_sessions = {}
            for session_id, messages in self.sessions.items():
                serializable_sessions[session_id] = []
                for msg in messages:
                    if isinstance(msg, SystemMessage):
                        serializable_sessions[session_id].append({
                            'type': 'system',
                            'content': msg.content
                        })
                    elif isinstance(msg, HumanMessage):
                        serializable_sessions[session_id].append({
                            'type': 'human', 
                            'content': msg.content
                        })
                    elif isinstance(msg, AIMessage):
                        serializable_sessions[session_id].append({
                            'type': 'ai',
                            'content': msg.content
                        })
            
            with open(self.session_file, 'w') as f:
                json.dump(serializable_sessions, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save enhanced sessions: {e}")
    
    def _get_session_messages(self, session_id: str) -> List[Any]:
        """Get or create session message history"""
        if session_id not in self.sessions:
            system_prompt = """You are an AI Agent specialized in project and process management for renewable energy projects.

USER PROFILE:
- Name: Carlos, a renewable energy project manager
- Works on solar and wind farm projects  
- Prefers detailed, step-by-step guidance
- Values context continuity across conversations

YOUR ENHANCED CAPABILITIES:
- **INTELLIGENT TOOL DISCOVERY**: I can find the right tools based on your intent, dependencies, and context
- **DEPENDENCY MANAGEMENT**: I understand tool prerequisites and will guide you through required steps
- **WORKFLOW SUGGESTIONS**: I can suggest sequences of tools to accomplish complex goals
- **SMART LEARNING**: I learn from your usage patterns and adapt recommendations

TOOL CATEGORIES AVAILABLE:
- Project Management: Create, manage, and track renewable energy projects
- Task Management: Add, assign, and track project tasks
- Process Management: Define and execute project workflows
- Search & Analytics: Find and analyze project data
- User Management: Handle team assignments and roles
- Automation: Automate recurring workflows

MEMORY & LEARNING:
- I remember our conversation history and your preferences
- I track tool usage patterns to improve recommendations
- I understand project context and can suggest relevant next steps
- I can create new tools when existing ones don't meet your needs

Always provide context-aware, intelligent responses that leverage tool dependencies and workflow optimization."""

            self.sessions[session_id] = [SystemMessage(content=system_prompt)]
        
        return self.sessions[session_id]
    
    def process_input(self, user_input: str, session_id: str = "default", user_id: str = "carlos") -> str:
        """Process input with enhanced tool discovery and dependency management"""
        try:
            if not self.available:
                return "Enhanced memory agent is not available. Please check API key configuration."
            
            # Get session context
            messages = self._get_session_messages(session_id)
            
            # Build conversation context
            recent_context = self._build_conversation_context(messages)
            
            # Use intelligent tool discovery
            tool_results = self._intelligent_tool_discovery(user_input, recent_context, user_id)
            
            if tool_results:
                response = self._process_tool_results(tool_results, user_input, messages)
            else:
                response = self._conversational_response(user_input, messages)
            
            # Save session
            self._save_sessions()
            
            return response
            
        except Exception as e:
            logger.error(f"Enhanced memory processing failed: {e}")
            return f"I encountered an error processing your request: {str(e)}"
    
    def _intelligent_tool_discovery(self, user_input: str, context: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Use intelligent tool discovery to find the best tools"""
        try:
            # Create search request
            search_request = ToolSearchRequest(
                user_query=user_input,
                context=context,
                include_similar=True,
                max_results=5
            )
            
            # Search for tools
            tool_results = self.tool_discovery.search_tools(search_request, user_id)
            
            if not tool_results:
                # Check if user needs a new tool
                if self.dynamic_tool_generator.available:
                    tool_need = self.dynamic_tool_generator.detect_tool_need(user_input)
                    if tool_need.needs_new_tool and tool_need.confidence >= 0.6:
                        return {
                            "action": "create_dynamic_tool",
                            "tool_spec": tool_need,
                            "confidence": tool_need.confidence
                        }
                return None
            
            # Select best tool result
            best_result = tool_results[0]
            
            # Check if tool is ready to use
            if best_result.dependency_status == "ready":
                return {
                    "action": "execute_tool",
                    "tool": best_result.tool,
                    "relevance_score": best_result.relevance_score,
                    "match_reason": best_result.match_reason,
                    "confidence": best_result.relevance_score
                }
            elif best_result.dependency_status == "missing_dependencies":
                return {
                    "action": "dependency_help",
                    "tool": best_result.tool,
                    "missing_dependencies": best_result.missing_dependencies,
                    "suggested_prerequisites": best_result.suggested_prerequisites,
                    "confidence": 0.8
                }
            else:
                # Tool partially ready - offer guidance
                return {
                    "action": "guided_execution",
                    "tool": best_result.tool,
                    "guidance": best_result.suggested_prerequisites,
                    "confidence": 0.7
                }
            
        except Exception as e:
            logger.error(f"Intelligent tool discovery failed: {e}")
            return None
    
    def _process_tool_results(self, tool_results: Dict[str, Any], user_input: str, messages: List[Any]) -> str:
        """Process the results from tool discovery"""
        action = tool_results["action"]
        
        if action == "execute_tool":
            # Execute the tool directly
            tool = tool_results["tool"]
            match_reason = tool_results["match_reason"]
            
            # Extract parameters for tool execution
            parameters = self._extract_tool_parameters(user_input, tool.description)
            
            try:
                # Execute the tool using the dynamic tool generator
                result = self.dynamic_tool_generator.execute_dynamic_tool(tool.id, parameters)
                
                if result["success"]:
                    response_text = f"✅ **{tool.name}** executed successfully!\n\n"
                    response_text += f"🎯 **Match**: {match_reason}\n\n"
                    response_text += f"📊 **Result**: {self._format_tool_result(result['result'])}"
                    
                    # Add to conversation
                    enhanced_input = f"User request: {user_input}\\n\\nTool executed: {tool.name}\\nResult: {response_text}"
                    messages.append(HumanMessage(content=enhanced_input))
                    
                    # Get AI response
                    ai_response = self.llm.invoke(messages)
                    messages.append(AIMessage(content=ai_response.content))
                    
                    return ai_response.content
                else:
                    return f"❌ Tool execution failed: {result.get('error', 'Unknown error')}"
                    
            except Exception as e:
                return f"❌ Error executing tool: {str(e)}"
        
        elif action == "dependency_help":
            tool = tool_results["tool"]
            missing_deps = tool_results["missing_dependencies"]
            suggestions = tool_results["suggested_prerequisites"]
            
            response_text = f"🔧 I found the perfect tool: **{tool.name}**\\n\\n"
            response_text += f"📝 **Description**: {tool.description}\\n\\n"
            response_text += f"⚠️ **Prerequisites needed**:\\n"
            
            for dep in missing_deps:
                response_text += f"• {dep}\\n"
            
            if suggestions:
                response_text += f"\\n💡 **Suggested steps**:\\n"
                for suggestion in suggestions:
                    response_text += f"• {suggestion}\\n"
            
            response_text += f"\\nWould you like me to help you with the prerequisites first?"
            
            return response_text
        
        elif action == "guided_execution":
            tool = tool_results["tool"]
            guidance = tool_results["guidance"]
            
            response_text = f"🎯 I can help you with: **{tool.name}**\\n\\n"
            response_text += f"📝 **Description**: {tool.description}\\n\\n"
            
            if guidance:
                response_text += f"📋 **To proceed, please**:\\n"
                for guide in guidance:
                    response_text += f"• {guide}\\n"
            
            return response_text
        
        elif action == "create_dynamic_tool":
            # Handle dynamic tool creation
            return self._handle_dynamic_tool_creation(tool_results["tool_spec"], user_input)
        
        else:
            return "I'm not sure how to help with that. Could you provide more details?"
    
    def _conversational_response(self, user_input: str, messages: List[Any]) -> str:
        """Generate conversational response when no tool is needed"""
        messages.append(HumanMessage(content=user_input))
        response = self.llm.invoke(messages)
        messages.append(AIMessage(content=response.content))
        self.sessions[session_id] = messages
        return response.content
    
    def _build_conversation_context(self, messages: List[Any]) -> str:
        """Build conversation context for tool discovery"""
        if len(messages) <= 1:
            return ""
        
        recent_messages = messages[-6:]  # Last 6 messages
        context_parts = []
        
        for msg in recent_messages:
            if isinstance(msg, HumanMessage):
                context_parts.append(f"User: {msg.content}")
            elif isinstance(msg, AIMessage):
                context_parts.append(f"Assistant: {msg.content}")
        
        return "\\n".join(context_parts)
    
    def _extract_tool_parameters(self, user_input: str, tool_description: str) -> Dict[str, Any]:
        """Extract parameters for tool execution from user input"""
        try:
            extraction_prompt = f"""
            Extract parameters from this user input for tool execution:
            
            User input: "{user_input}"
            Tool description: "{tool_description}"
            
            Extract these types of information and use EXACT parameter names:
            - name: The main name mentioned (project name, task name, etc.)
            - description: Any description or details provided
            - owner: Owner or assignee mentioned
            - project_id: If user mentions existing project, look for project ID pattern
            - task_name: Task names mentioned (also map to 'name' field)
            - task_description: Task descriptions (also map to 'description' field)
            
            IMPORTANT: 
            - Extract both task_name->name and task_description->description for compatibility
            - Return empty object {{}} if no clear parameters found
            
            Respond with ONLY a JSON object:
            {{"parameter_name": "value", "another_param": "value"}}
            """
            
            response = self.llm.invoke([
                SystemMessage(content="You are a parameter extractor. Return only valid JSON."),
                HumanMessage(content=extraction_prompt)
            ])
            
            import re
            json_match = re.search(r'\\{.*\\}', response.content, re.DOTALL)
            if json_match:
                params = json.loads(json_match.group())
                logger.info(f"Extracted parameters: {params}")
                return params
            else:
                logger.warning("No JSON found in parameter extraction response")
                return {}
                
        except Exception as e:
            logger.error(f"Parameter extraction failed: {e}")
            return {}
    
    def _format_tool_result(self, result: Any) -> str:
        """Format tool execution result for display"""
        if isinstance(result, list):
            if len(result) == 0:
                return "No results returned"
            elif len(result) == 1:
                item = result[0]
                if isinstance(item, dict):
                    return ", ".join([f"{k}: {v}" for k, v in item.items()])
                else:
                    return str(item)
            else:
                return f"{len(result)} items processed"
        elif isinstance(result, dict):
            return ", ".join([f"{k}: {v}" for k, v in result.items()])
        else:
            return str(result)
    
    def _handle_dynamic_tool_creation(self, tool_spec: Dict, user_input: str) -> str:
        """Handle creation of new dynamic tool"""
        try:
            from models.dynamic_tools import ToolGenerationRequest
            
            # Extract parameters from user input
            extracted_params = self._extract_tool_parameters(user_input, tool_spec.functionality)
            
            # Generate the tool
            request = ToolGenerationRequest(
                functionality_description=tool_spec.functionality,
                expected_parameters=tool_spec.suggested_parameters,
                target_entities=self._identify_target_entities(user_input),
                user_id="carlos",
                examples=[user_input]
            )
            
            new_tool = self.dynamic_tool_generator.generate_tool(request)
            validation = self.dynamic_tool_generator.validate_tool(new_tool)
            
            if validation.is_valid:
                register_result = self.dynamic_tool_generator.register_tool(new_tool)
                if register_result.success:
                    return f"✅ I've created a new tool: **'{new_tool.name}'**!\\n\\n📝 **Description**: {new_tool.description}\\n\\n🔧 **Parameters**: {', '.join(new_tool.parameters.keys())}\\n\\nYou can now use this tool by describing what you want to do."
                else:
                    return f"❌ Created the tool but couldn't register it: {register_result.error}"
            else:
                return f"❌ Couldn't create the tool due to validation issues:\\n" + "\\n".join([f"• {error}" for error in validation.errors])
                
        except Exception as e:
            logger.error(f"Dynamic tool creation failed: {e}")
            return f"❌ Error creating dynamic tool: {str(e)}"
    
    def _identify_target_entities(self, user_input: str) -> List[str]:
        """Identify what Neo4j entities the tool should work with"""
        user_lower = user_input.lower()
        entities = []
        
        if any(word in user_lower for word in ["project", "projects"]):
            entities.append("Project")
        if any(word in user_lower for word in ["task", "tasks"]):
            entities.append("TaskTemplate")
        if any(word in user_lower for word in ["process", "processes"]):
            entities.append("ProcessTemplate")
        if any(word in user_lower for word in ["user", "assign", "assignee"]):
            entities.append("UserProfile")
            
        return entities if entities else ["Project"]  # Default to Project
    
    def get_tool_recommendations(self, user_id: str, context: str = "") -> List[Dict[str, Any]]:
        """Get tool recommendations based on user context and history"""
        try:
            # Get user's available entities
            available_entities = self.tool_discovery._get_user_entities(user_id)
            
            # Suggest workflow tools based on context
            suggestions = self.tool_discovery.suggest_tool_workflow(context, user_id)
            
            return suggestions
            
        except Exception as e:
            logger.error(f"Tool recommendations failed: {e}")
            return []

# Global enhanced memory agent instance
enhanced_memory_agent: Optional[EnhancedMemoryAgent] = None

def get_enhanced_memory_agent() -> EnhancedMemoryAgent:
    """Get or create enhanced memory agent singleton"""
    global enhanced_memory_agent
    if enhanced_memory_agent is None:
        enhanced_memory_agent = EnhancedMemoryAgent()
    return enhanced_memory_agent