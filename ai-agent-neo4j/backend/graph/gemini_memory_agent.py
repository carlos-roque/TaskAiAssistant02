"""
Gemini Memory Agent
Uses Gemini 2.5 Flash's native 1M token context window for persistent memory.
"""

import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from tools.project_tools import get_project_tools
from tools.learning_tools import get_learning_tools
from models.domain import CreateProjectRequest, CreateProcessTemplateRequest, SemanticSearchRequest
from models.learning import CollectFeedbackRequest, FeedbackType, InteractionType

logger = logging.getLogger(__name__)

class GeminiMemoryAgent:
    def __init__(self):
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        self.project_tools = get_project_tools()
        self.learning_tools = get_learning_tools()
        
        # Initialize Gemini with large context
        if self.gemini_api_key and self.gemini_api_key != "your_gemini_api_key_here":
            self.llm = ChatGoogleGenerativeAI(
                model="gemini-2.5-flash",  # 1M token context, better performance
                google_api_key=self.gemini_api_key,
                temperature=0.1
            )
            self.available = True
            logger.info("Gemini Memory Agent initialized with 1M context window")
        else:
            self.llm = None
            self.available = False
            logger.warning("Gemini API key not available, memory agent disabled")
        
        # Session storage for conversation contexts
        self.sessions: Dict[str, List[Dict[str, Any]]] = {}
        self.session_file = "/tmp/gemini_sessions.json"
        self._load_sessions()
    
    def _load_sessions(self):
        """Load existing sessions from storage"""
        try:
            if os.path.exists(self.session_file):
                with open(self.session_file, 'r') as f:
                    data = json.load(f)
                    # Convert back to message objects
                    for session_id, messages in data.items():
                        self.sessions[session_id] = []
                        for msg in messages:
                            if msg['type'] == 'system':
                                self.sessions[session_id].append(SystemMessage(content=msg['content']))
                            elif msg['type'] == 'human':
                                self.sessions[session_id].append(HumanMessage(content=msg['content']))
                            elif msg['type'] == 'ai':
                                self.sessions[session_id].append(AIMessage(content=msg['content']))
                logger.info(f"Loaded {len(self.sessions)} sessions from storage")
        except Exception as e:
            logger.warning(f"Could not load sessions: {e}")
            self.sessions = {}
    
    def _save_sessions(self):
        """Save sessions to persistent storage"""
        try:
            # Convert message objects to serializable format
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
            logger.error(f"Could not save sessions: {e}")
    
    def _get_session_messages(self, session_id: str) -> List[Any]:
        """Get or create session message history"""
        if session_id not in self.sessions:
            # Initialize new session with system prompt
            system_prompt = """You are an AI Agent specialized in project and process management for renewable energy projects.

USER PROFILE:
- Name: Carlos, a renewable energy project manager
- Works on solar and wind farm projects  
- Prefers detailed, step-by-step guidance
- Values context continuity across conversations

YOUR CAPABILITIES:
- Create and manage projects (create_project, list_projects)
- Create and manage process templates (create_process_template, list_processes)
- Search knowledge graph (semantic_search)
- Guide users through multi-step workflows
- Maintain conversation context and remember previous discussions

MEMORY INSTRUCTIONS:
- Remember what we discussed in previous messages
- If user refers to "the project" or "that process", recall from context
- When starting workflows, guide user through all required steps
- Track workflow progress and continue where we left off
- Remember user preferences and project details

WORKFLOW EXAMPLES:
1. Project Creation: Guide user to provide name, description, owner
2. Process Updates: Help identify target process, then guide through modifications
3. Multi-step Operations: Break into steps and track progress

Always maintain helpful, context-aware responses that build on our conversation history."""

            self.sessions[session_id] = [SystemMessage(content=system_prompt)]
        
        return self.sessions[session_id]
    
    def _truncate_context_if_needed(self, messages: List[Any]) -> List[Any]:
        """Truncate old messages if approaching context limit"""
        # Rough estimate: 1 token ≈ 4 characters
        # Keep under 800K tokens (3.2M characters) to leave room for response
        total_chars = sum(len(msg.content) for msg in messages)
        
        if total_chars > 3200000:  # 3.2M character limit
            logger.info(f"Context size {total_chars} chars, truncating...")
            
            # Keep system message and recent messages
            system_msg = messages[0] if messages and isinstance(messages[0], SystemMessage) else None
            recent_messages = messages[-40:]  # Keep last 40 exchanges
            
            if system_msg:
                truncated = [system_msg] + recent_messages
            else:
                truncated = recent_messages
            
            # Add context bridge message
            bridge_msg = SystemMessage(content="[Previous conversation context was summarized to stay within limits. Continue naturally based on recent messages.]")
            return [truncated[0], bridge_msg] + truncated[1:]
        
        return messages
    
    def _execute_tool_call(self, tool_name: str, parameters: Dict[str, Any]) -> str:
        """Execute tool calls and return results"""
        try:
            if tool_name == "create_project":
                request = CreateProjectRequest(**parameters)
                result = self.project_tools.create_project(request)
                return f"Project creation result: {result.message}"
                
            elif tool_name == "list_projects":
                result = self.project_tools.list_projects()
                if result.success and result.data:
                    projects = [f"• {p.name} - {p.description} (owner: {p.owner})" for p in result.data]
                    return f"Found {len(result.data)} projects:\n" + "\n".join(projects)
                return "No projects found."
                
            elif tool_name == "create_process_template":
                request = CreateProcessTemplateRequest(**parameters)
                result = self.project_tools.create_process_template(request)
                return f"Process template creation result: {result.message}"
                
            elif tool_name == "list_processes":
                project_id = parameters.get("project_id")
                result = self.project_tools.list_processes(project_id)
                if result.success and result.data:
                    processes = [f"• {p.name} - {p.description}" for p in result.data]
                    return f"Found {len(result.data)} process templates:\n" + "\n".join(processes)
                return "No process templates found."
                
            elif tool_name == "semantic_search":
                request = SemanticSearchRequest(**parameters)
                result = self.project_tools.semantic_search(request)
                if result.success and result.data:
                    items = [f"• {item.name} ({item.label}) - {item.description} (score: {item.score:.3f})" 
                            for item in result.data]
                    return f"Found {len(result.data)} relevant items:\n" + "\n".join(items)
                return "No relevant items found."
                
            else:
                return f"Unknown tool: {tool_name}"
                
        except Exception as e:
            logger.error(f"Tool execution failed: {e}")
            return f"Tool execution failed: {str(e)}"
    
    def _analyze_user_intent(self, user_input: str, conversation_context: str) -> Dict[str, Any]:
        """Analyze user intent using Gemini to determine the right action"""
        analysis_prompt = f"""You are an AI agent analyzer. Analyze this user message and determine the appropriate action.

CONVERSATION CONTEXT:
{conversation_context}

USER MESSAGE: "{user_input}"

AVAILABLE ACTIONS:
1. create_project - Create a new project (needs: name, description, owner)
2. list_projects - List all projects in the system
3. create_process_template - Create a process template (needs: name, description, owner, tasks)
4. list_processes - List process templates
5. semantic_search - Search for projects/processes/tasks by keywords
6. conversational - No tool needed, just respond conversationally

ANALYSIS RULES:
- If user asks to create/add/new project → create_project
- If user asks to list/show/what projects → list_projects
- If user asks to create/add/new process → create_process_template
- If user asks to list/show/what processes → list_processes
- If user asks to find/search/look for something → semantic_search
- If user is asking about something we discussed → check if tool needed or conversational
- If user provides project details (name, description, owner) → create_project with extraction

Respond with ONLY a JSON object:
{{"action": "action_name", "needs_extraction": true/false, "search_query": "text", "confidence": 0.0-1.0}}

Examples:
- "create a new project" → {{"action": "create_project", "needs_extraction": false, "confidence": 0.9}}
- "list all projects" → {{"action": "list_projects", "needs_extraction": false, "confidence": 0.95}}
- "find wind projects" → {{"action": "semantic_search", "search_query": "wind projects", "confidence": 0.9}}
- "what did we create?" → {{"action": "conversational", "needs_extraction": false, "confidence": 0.8}}"""

        try:
            intent_messages = [
                SystemMessage(content="You are a precise intent analyzer. Return only valid JSON."),
                HumanMessage(content=analysis_prompt)
            ]
            response = self.llm.invoke(intent_messages)
            
            # Parse JSON response
            import re
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                import json
                return json.loads(json_match.group())
            else:
                # Fallback analysis
                return self._fallback_intent_analysis(user_input)
                
        except Exception as e:
            logger.error(f"Intent analysis failed: {e}")
            return self._fallback_intent_analysis(user_input)
    
    def _fallback_intent_analysis(self, user_input: str) -> Dict[str, Any]:
        """Fallback intent analysis using simple keyword matching"""
        user_lower = user_input.lower()
        
        if any(phrase in user_lower for phrase in ["create project", "new project", "add project"]):
            return {"action": "create_project", "needs_extraction": True, "confidence": 0.8}
        elif any(phrase in user_lower for phrase in ["list projects", "show projects", "what projects", "all projects"]):
            return {"action": "list_projects", "needs_extraction": False, "confidence": 0.9}
        elif any(phrase in user_lower for phrase in ["create process", "new process", "add process"]):
            return {"action": "create_process_template", "needs_extraction": True, "confidence": 0.8}
        elif any(phrase in user_lower for phrase in ["list processes", "show processes", "what processes", "all processes"]):
            return {"action": "list_processes", "needs_extraction": False, "confidence": 0.9}
        elif any(phrase in user_lower for phrase in ["find", "search", "look for", "show me"]):
            return {"action": "semantic_search", "search_query": user_input, "confidence": 0.7}
        else:
            return {"action": "conversational", "needs_extraction": False, "confidence": 0.6}
    
    def process_input(self, user_input: str, session_id: str = "default", user_id: str = "carlos") -> str:
        """Process input with Gemini's native memory, learning, and proper tool execution"""
        try:
            if not self.available:
                return "Gemini memory agent is not available. Please check API key configuration."
            
            # Initialize user profile if needed
            self.learning_tools.create_or_update_user_profile(user_id, "Carlos Roque", "renewable_energy_manager")
            
            # Get user preferences and learned patterns
            user_profile = self.learning_tools.get_user_profile(user_id)
            
            # Get session context
            messages = self._get_session_messages(session_id)
            
            # Build conversation context for intent analysis
            recent_context = ""
            if len(messages) > 1:
                recent_messages = messages[-6:]  # Last 6 messages for context
                context_parts = []
                for msg in recent_messages:
                    if isinstance(msg, HumanMessage):
                        context_parts.append(f"User: {msg.content}")
                    elif isinstance(msg, AIMessage):
                        context_parts.append(f"Assistant: {msg.content}")
                recent_context = "\n".join(context_parts)
            
            # Analyze user intent
            intent = self._analyze_user_intent(user_input, recent_context)
            logger.info(f"Intent analysis: {intent}")
            
            # Get adaptive suggestions based on learned patterns
            suggestions = self.learning_tools.get_adaptive_suggestions(
                user_id, intent["action"], {"input": user_input}
            )
            
            # Execute tools based on intent
            tool_result = None
            if intent["action"] != "conversational":
                tool_result = self._execute_tool_based_on_intent(intent, user_input, suggestions)
                logger.info(f"Tool result: {tool_result}")
            
            # Prepare context for Gemini with learning insights
            if tool_result:
                # Add user input, tool result, and learning context
                learning_context = self._build_learning_context(user_profile, suggestions)
                enhanced_input = f"""User request: {user_input}

Actual database result: {tool_result}

{learning_context}

Please respond based on the actual database result and user preferences, not assumptions."""
                messages.append(HumanMessage(content=enhanced_input))
            else:
                # For conversational responses, include user preferences
                learning_context = self._build_learning_context(user_profile, suggestions)
                enhanced_input = f"""User request: {user_input}

{learning_context}

Please respond according to the user's communication style and preferences."""
                messages.append(HumanMessage(content=enhanced_input))
            
            # Truncate if needed to stay within context limits
            messages = self._truncate_context_if_needed(messages)
            
            # Get response from Gemini
            response = self.llm.invoke(messages)
            
            # Add AI response to conversation
            messages.append(AIMessage(content=response.content))
            
            # Update session
            self.sessions[session_id] = messages
            self._save_sessions()
            
            return response.content
            
        except Exception as e:
            logger.error(f"Gemini memory processing failed: {e}")
            return f"I encountered an error processing your request: {str(e)}"
    
    def _execute_tool_based_on_intent(self, intent: Dict[str, Any], user_input: str, suggestions: Dict[str, Any] = None) -> str:
        """Execute the appropriate tool based on intent analysis"""
        action = intent["action"]
        
        try:
            if action == "list_projects":
                return self._execute_tool_call("list_projects", {})
            
            elif action == "list_processes":
                return self._execute_tool_call("list_processes", {})
            
            elif action == "semantic_search":
                query = intent.get("search_query", user_input)
                return self._execute_tool_call("semantic_search", {
                    "query": query,
                    "labels": ["Project", "ProcessTemplate", "TaskTemplate"],
                    "limit": 5
                })
            
            elif action == "create_project":
                if intent.get("needs_extraction", True):
                    # Extract project details from user input
                    extracted = self._extract_project_details(user_input)
                    if extracted:
                        return self._execute_tool_call("create_project", extracted)
                    else:
                        return "To create a project, please provide: project name, description, and owner."
                else:
                    return "To create a project, please provide: project name, description, and owner."
            
            elif action == "create_process_template":
                return "To create a process template, please provide: process name, description, owner, and list of tasks."
            
            else:
                return None
                
        except Exception as e:
            logger.error(f"Tool execution failed for {action}: {e}")
            return f"Tool execution failed: {str(e)}"
    
    def _extract_project_details(self, user_input: str) -> Optional[Dict[str, str]]:
        """Extract project details from user input using Gemini"""
        extraction_prompt = f"""Extract project information from this user input: "{user_input}"

Look for:
- Project name
- Description 
- Owner

Common patterns:
- "Name: X, Description: Y, Owner: Z"
- "create project X with description Y for owner Z"
- "project called X, description Y, owner Z"

If you find all three pieces of information, respond with ONLY a JSON object:
{{"name": "project_name", "description": "project_description", "owner": "project_owner"}}

If information is missing, respond with:
{{"error": "Missing information", "missing": ["name", "description", "owner"]}}

Examples:
- "create project Wind Farm Montana, description: 200MW facility, owner: Green Corp" → {{"name": "Wind Farm Montana", "description": "200MW facility", "owner": "Green Corp"}}
- "new project Solar Array" → {{"error": "Missing information", "missing": ["description", "owner"]}}"""

        try:
            extraction_messages = [
                SystemMessage(content="You are a data extractor. Return only valid JSON."),
                HumanMessage(content=extraction_prompt)
            ]
            response = self.llm.invoke(extraction_messages)
            
            # Parse JSON response
            import re
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                import json
                result = json.loads(json_match.group())
                if "error" not in result:
                    return result
                else:
                    logger.info(f"Extraction failed: {result}")
                    return None
            else:
                return None
                
        except Exception as e:
            logger.error(f"Project detail extraction failed: {e}")
            return None
    
    def get_agent_status(self) -> Dict[str, Any]:
        """Get agent status"""
        return {
            "status": "active" if self.available else "unavailable",
            "agent_type": "gemini_memory",
            "context_window": "1M tokens",
            "active_sessions": len(self.sessions),
            "gemini_available": self.available
        }
    
    def get_session_info(self, session_id: str) -> Dict[str, Any]:
        """Get session information"""
        if session_id in self.sessions:
            messages = self.sessions[session_id]
            total_chars = sum(len(msg.content) for msg in messages)
            return {
                "session_id": session_id,
                "message_count": len(messages),
                "total_characters": total_chars,
                "estimated_tokens": total_chars // 4,
                "context_usage": f"{(total_chars / 4000000) * 100:.1f}%"  # % of 1M token limit
            }
        return {"error": "Session not found"}
    
    def _build_learning_context(self, user_profile: Dict[str, Any], suggestions: Dict[str, Any]) -> str:
        """Build learning context for enhanced responses"""
        if not user_profile and not suggestions.get("patterns"):
            return ""
        
        context_parts = []
        
        if user_profile:
            context_parts.append("USER PROFILE:")
            context_parts.append(f"- Name: {user_profile.get('name', 'User')}")
            context_parts.append(f"- Role: {user_profile.get('role', 'user')}")
            context_parts.append(f"- Communication Style: {user_profile.get('communication_style', 'detailed')}")
            
            preferences = user_profile.get('preferences', {})
            if preferences:
                context_parts.append("- Preferences:")
                for key, value in preferences.items():
                    context_parts.append(f"  • {key}: {value}")
        
        patterns = suggestions.get("patterns", [])
        if patterns:
            context_parts.append("\nLEARNED PATTERNS:")
            for pattern in patterns:
                context_parts.append(f"- {pattern['description']}")
                if pattern.get('examples'):
                    context_parts.append(f"  Examples: {pattern['examples']}")
        
        return "\n".join(context_parts)
    
    def collect_user_feedback(self, user_id: str, session_id: str, feedback_type: str, 
                            original_request: str, agent_response: str, user_feedback: str,
                            suggested_improvement: str = None) -> str:
        """Collect user feedback for learning"""
        try:
            # Map feedback type
            feedback_type_enum = FeedbackType(feedback_type.lower())
            
            # Determine interaction type from context
            interaction_type = InteractionType.GENERAL_CHAT
            if "project" in original_request.lower():
                interaction_type = InteractionType.PROJECT_CREATION
            elif "process" in original_request.lower():
                interaction_type = InteractionType.PROCESS_CREATION
            elif "search" in original_request.lower() or "find" in original_request.lower():
                interaction_type = InteractionType.SEARCH_QUERY
            
            # Create feedback request
            feedback_request = CollectFeedbackRequest(
                session_id=session_id,
                feedback_type=feedback_type_enum,
                interaction_type=interaction_type,
                original_request=original_request,
                agent_response=agent_response,
                user_feedback=user_feedback,
                suggested_improvement=suggested_improvement
            )
            
            # Collect feedback
            result = self.learning_tools.collect_feedback(user_id, feedback_request)
            
            if result.success:
                insights_text = ""
                if result.learned_insights:
                    insights_text = f"\n\nI've learned: {', '.join(result.learned_insights)}"
                return f"Thank you for the feedback! I'll use this to improve my responses.{insights_text}"
            else:
                return "Thank you for the feedback! I'll work on improving."
                
        except Exception as e:
            logger.error(f"Failed to collect feedback: {e}")
            return "Thank you for the feedback! I'll work on improving."
    
    def get_user_learning_summary(self, user_id: str) -> str:
        """Get a summary of what the agent has learned about the user"""
        try:
            user_profile = self.learning_tools.get_user_profile(user_id)
            patterns = self.learning_tools.get_user_patterns(user_id)
            
            if not user_profile and not patterns:
                return "I haven't learned specific patterns about your preferences yet. Please provide feedback to help me improve!"
            
            summary_parts = []
            
            if user_profile:
                summary_parts.append(f"**User Profile**: {user_profile.get('name', 'Unknown')} - {user_profile.get('role', 'user')}")
                summary_parts.append(f"**Communication Style**: {user_profile.get('communication_style', 'detailed')}")
                
                preferences = user_profile.get('preferences', {})
                if preferences:
                    summary_parts.append("**Preferences**:")
                    for key, value in preferences.items():
                        summary_parts.append(f"  • {key}: {value}")
            
            if patterns:
                summary_parts.append(f"\n**Learned Patterns** ({len(patterns)} patterns):")
                for pattern in patterns[:5]:  # Show top 5 patterns
                    confidence = pattern['confidence']
                    frequency = pattern['frequency']
                    summary_parts.append(f"  • {pattern['description']} (confidence: {confidence:.1f}, frequency: {frequency})")
            
            return "\n".join(summary_parts)
            
        except Exception as e:
            logger.error(f"Failed to get learning summary: {e}")
            return "I'm having trouble accessing my learning data right now."

# Global Gemini memory agent instance  
gemini_memory_agent: Optional[GeminiMemoryAgent] = None

def get_gemini_memory_agent() -> GeminiMemoryAgent:
    """Get or create Gemini memory agent singleton"""
    global gemini_memory_agent
    if gemini_memory_agent is None:
        gemini_memory_agent = GeminiMemoryAgent()
    return gemini_memory_agent