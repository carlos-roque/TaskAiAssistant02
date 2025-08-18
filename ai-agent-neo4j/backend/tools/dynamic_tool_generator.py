"""
Dynamic Tool Generator
Generates new tools based on user requirements using LLM and templates.
"""

import uuid
import json
import re
from datetime import datetime
from typing import Dict, Any, List, Optional
import logging

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage
import os

from database.connection import get_neo4j_connection
from app.embedding import get_embedding_service
from models.dynamic_tools import (
    DynamicTool, ToolGenerationRequest, ToolValidationResult, 
    ToolNeedDetection, ToolType, ToolStatus, DynamicToolResponse
)
from tools.tool_templates import ToolTemplates

logger = logging.getLogger(__name__)

class DynamicToolGenerator:
    def __init__(self):
        self.db = get_neo4j_connection()
        self.embedding_service = get_embedding_service()
        self.templates = ToolTemplates()
        
        # Initialize Gemini for code generation
        gemini_api_key = os.getenv("GEMINI_API_KEY")
        if gemini_api_key and gemini_api_key != "your_gemini_api_key_here":
            self.llm = ChatGoogleGenerativeAI(
                model="gemini-2.5-flash",
                google_api_key=gemini_api_key,
                temperature=0.1
            )
            self.available = True
        else:
            self.llm = None
            self.available = False
            logger.warning("Gemini API key not available, dynamic tool generation disabled")
            
        # Registry of active dynamic tools
        self.active_tools: Dict[str, DynamicTool] = {}
        self._load_active_tools()
    
    def _load_active_tools(self):
        """Load active dynamic tools from Neo4j"""
        try:
            query = """
            MATCH (dt:DynamicTool {status: 'active'})
            RETURN dt.id as id, dt.name as name, dt.description as description,
                   dt.tool_type as tool_type, dt.parameters as parameters,
                   dt.cypher_template as cypher_template, dt.python_code as python_code,
                   dt.created_by as created_by, dt.created_at as created_at,
                   dt.updated_at as updated_at, dt.usage_count as usage_count,
                   dt.confidence as confidence, dt.success_rate as success_rate,
                   dt.tags as tags
            """
            
            results = self.db.execute_query(query)
            
            for record in results:
                # Convert Neo4j DateTime to Python datetime
                created_at = record['created_at']
                if hasattr(created_at, 'to_native'):
                    created_at = created_at.to_native()
                elif hasattr(created_at, 'isoformat'):
                    created_at = datetime.fromisoformat(created_at.isoformat())
                    
                updated_at = record['updated_at']
                if hasattr(updated_at, 'to_native'):
                    updated_at = updated_at.to_native()
                elif hasattr(updated_at, 'isoformat'):
                    updated_at = datetime.fromisoformat(updated_at.isoformat())
                
                tool = DynamicTool(
                    id=record['id'],
                    name=record['name'],
                    description=record['description'],
                    tool_type=ToolType(record['tool_type']),
                    parameters=json.loads(record['parameters']) if record['parameters'] else {},
                    cypher_template=record['cypher_template'],
                    python_code=record['python_code'],
                    created_by=record['created_by'],
                    created_at=created_at,
                    updated_at=updated_at,
                    status=ToolStatus.ACTIVE,
                    usage_count=record['usage_count'] or 0,
                    confidence=record['confidence'] or 0.5,
                    success_rate=record['success_rate'] or 1.0,
                    tags=record['tags'] or []
                )
                self.active_tools[tool.id] = tool
                
            logger.info(f"Loaded {len(self.active_tools)} active dynamic tools")
            
        except Exception as e:
            logger.error(f"Failed to load active tools: {e}")
            self.active_tools = {}
    
    def detect_tool_need(self, user_input: str) -> ToolNeedDetection:
        """Detect if user is requesting new functionality that requires a new tool"""
        if not self.available:
            return ToolNeedDetection(needs_new_tool=False, confidence=0.0)
            
        try:
            # Get list of existing tools
            existing_tools = [
                "create_project", "list_projects", "create_process_template", 
                "list_processes", "semantic_search"
            ] + list(self.active_tools.keys())
            
            analysis_prompt = f"""
            Analyze if this user request needs a new tool that doesn't exist:
            
            User request: "{user_input}"
            
            Existing tools: {', '.join(existing_tools)}
            
            Determine if:
            1. User is asking for functionality that doesn't exist in current tools
            2. User is explicitly requesting a new tool/capability
            3. User describes a workflow that requires new operations
            
            Consider these patterns as needing new tools:
            - "I need a tool to..."
            - "Can you add functionality to..."
            - "How do I [do something not covered by existing tools]"
            - Actions like "add tasks to projects", "assign users", "update status"
            
            Respond with ONLY a JSON object:
            {{
                "needs_new_tool": true/false,
                "confidence": 0.0-1.0,
                "tool_name": "suggested_tool_name",
                "functionality": "what the tool should do",
                "suggested_parameters": ["param1", "param2"],
                "similar_existing_tools": ["existing_tool1"]
            }}
            
            Examples:
            - "I need to add tasks to my projects" → {{"needs_new_tool": true, "tool_name": "add_task_to_project", "functionality": "Add tasks to existing projects"}}
            - "List all my projects" → {{"needs_new_tool": false, "confidence": 0.9}}
            """
            
            response = self.llm.invoke([
                SystemMessage(content="You are a tool need analyzer. Return only valid JSON."),
                HumanMessage(content=analysis_prompt)
            ])
            
            # Parse JSON response
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                result_data = json.loads(json_match.group())
                return ToolNeedDetection(**result_data)
            else:
                # Fallback to keyword analysis
                return self._fallback_need_detection(user_input)
                
        except Exception as e:
            logger.error(f"Tool need detection failed: {e}")
            return self._fallback_need_detection(user_input)
    
    def _fallback_need_detection(self, user_input: str) -> ToolNeedDetection:
        """Fallback tool need detection using simple patterns"""
        user_lower = user_input.lower()
        
        # Keywords that suggest new tool needs
        new_tool_indicators = [
            "i need a tool", "add functionality", "new capability", 
            "how do i add", "how can i create", "add task", "assign", 
            "update status", "delete", "modify"
        ]
        
        if any(indicator in user_lower for indicator in new_tool_indicators):
            return ToolNeedDetection(
                needs_new_tool=True,
                confidence=0.7,
                tool_name="custom_tool",
                functionality=user_input,
                suggested_parameters=["id", "name", "description"]
            )
        
        return ToolNeedDetection(needs_new_tool=False, confidence=0.9)
    
    def generate_tool(self, request: ToolGenerationRequest) -> DynamicTool:
        """Generate new tool based on user requirements"""
        if not self.available:
            raise Exception("Tool generation requires Gemini API access")
            
        try:
            # Check if we have a matching template
            matching_templates = self.templates.find_matching_templates(request.functionality_description)
            
            generation_prompt = f"""
            Generate a Neo4j-based tool for: {request.functionality_description}
            
            Requirements:
            - Parameters: {request.expected_parameters}
            - Target entities: {request.target_entities}
            - User examples: {request.examples}
            
            Available templates: {matching_templates}
            
            CRITICAL SCHEMA REQUIREMENTS:
            - ALL entities MUST have an 'id' field (use randomUUID() for new entities)
            - ALL entities MUST have 'created_at: datetime()' for new entities
            - Project MUST have: id, name, description, owner, created_at, embedding
            - TaskTemplate MUST have: id, name, description, created_at, embedding
            - ProcessTemplate MUST have: id, name, description, owner, created_at, embedding
            
            PARAMETER NAMING CONVENTIONS:
            - Use exact field names: $name, $description, $owner (NOT $project_name, $task_name)
            - For references use: $project_id, $task_id, $process_id
            - Always include $embedding parameter for text entities
            
            Common relationships:
            - (Project)-[:HAS_TASK]->(TaskTemplate)
            - (Project)-[:USES_PROCESS_VERSION]->(ProcessVersion)
            - (UserProfile)-[:ASSIGNED_TO]->(TaskTemplate)
            
            Respond with ONLY a JSON object:
            {{
                "tool_name": "snake_case_name",
                "description": "Clear description of what tool does",
                "tool_type": "create|read|update|delete|search",
                "parameters": {{"param_name": "type"}},
                "cypher_template": "MATCH ... CREATE/SET/DELETE ... RETURN ...",
                "tags": ["tag1", "tag2"]
            }}
            
            Example for project creation:
            {{
                "tool_name": "create_project",
                "description": "Create a new project with name, description and owner",
                "tool_type": "create",
                "parameters": {{"name": "string", "description": "string", "owner": "string"}},
                "cypher_template": "CREATE (p:Project {{id: randomUUID(), name: $name, description: $description, owner: $owner, embedding: $embedding, created_at: datetime()}}) RETURN p.id as project_id, p.name as name, p.description as description, p.owner as owner",
                "tags": ["project", "management"]
            }}
            
            Example for task creation:
            {{
                "tool_name": "add_task_to_project",
                "description": "Add a new task to an existing project",
                "tool_type": "create",
                "parameters": {{"project_id": "string", "name": "string", "description": "string"}},
                "cypher_template": "MATCH (p:Project {{id: $project_id}}) CREATE (t:TaskTemplate {{id: randomUUID(), name: $name, description: $description, embedding: $embedding, created_at: datetime()}}) CREATE (p)-[:HAS_TASK]->(t) RETURN t.id as task_id, t.name as name, p.name as project_name",
                "tags": ["project", "task", "management"]
            }}
            """
            
            response = self.llm.invoke([
                SystemMessage(content="You are a Neo4j tool generator. Return only valid JSON."),
                HumanMessage(content=generation_prompt)
            ])
            
            # Parse JSON response
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if not json_match:
                raise Exception("Failed to parse tool generation response")
                
            tool_data = json.loads(json_match.group())
            
            # Create DynamicTool object
            tool_id = f"{tool_data['tool_name']}-{str(uuid.uuid4())[:8]}"
            
            tool = DynamicTool(
                id=tool_id,
                name=tool_data['tool_name'],
                description=tool_data['description'],
                tool_type=ToolType(tool_data['tool_type']),
                parameters=tool_data['parameters'],
                cypher_template=tool_data['cypher_template'],
                created_by=request.user_id,
                created_at=datetime.now(),
                updated_at=datetime.now(),
                tags=tool_data.get('tags', [])
            )
            
            return tool
            
        except Exception as e:
            logger.error(f"Tool generation failed: {e}")
            raise Exception(f"Failed to generate tool: {str(e)}")
    
    def validate_tool(self, tool: DynamicTool) -> ToolValidationResult:
        """Validate generated tool before registration"""
        errors = []
        warnings = []
        safety_score = 1.0
        
        try:
            # 1. Validate Cypher syntax
            cypher = tool.cypher_template
            
            # Check for dangerous operations
            dangerous_patterns = [
                r'\bDROP\b', r'\bDELETE\s+(?!\()', r'\bDETACH\s+DELETE\b',
                r'\bCREATE\s+INDEX\b', r'\bDROP\s+INDEX\b'
            ]
            
            for pattern in dangerous_patterns:
                if re.search(pattern, cypher, re.IGNORECASE):
                    if 'DELETE' in pattern and tool.tool_type == ToolType.DELETE:
                        warnings.append(f"Tool contains DELETE operation - requires admin approval")
                        safety_score *= 0.8
                    else:
                        errors.append(f"Dangerous operation detected: {pattern}")
                        safety_score *= 0.3
            
            # 2. Validate parameter usage
            required_params = set(re.findall(r'\$([a-zA-Z_][a-zA-Z0-9_]*)', cypher))
            defined_params = set(tool.parameters.keys())
            
            # Check for undefined parameters
            undefined_params = required_params - defined_params
            if undefined_params:
                errors.append(f"Undefined parameters in Cypher: {undefined_params}")
            
            # Check for unused parameters
            unused_params = defined_params - required_params
            if unused_params:
                warnings.append(f"Unused parameters defined: {unused_params}")
            
            # 3. Test Cypher syntax by explaining query
            try:
                explain_query = f"EXPLAIN {cypher}"
                # Replace parameters with dummy values for syntax check
                test_cypher = cypher
                for param in required_params:
                    if param == 'embedding':
                        test_cypher = test_cypher.replace(f'${param}', '[0.1, 0.2, 0.3]')
                    else:
                        test_cypher = test_cypher.replace(f'${param}', f"'test_{param}'")
                
                explain_result = self.db.execute_query(f"EXPLAIN {test_cypher}")
                
            except Exception as e:
                errors.append(f"Cypher syntax error: {str(e)}")
                safety_score *= 0.1
            
            # 4. Validate tool metadata
            if not tool.name or len(tool.name) < 3:
                errors.append("Tool name too short")
                
            if not tool.description or len(tool.description) < 10:
                warnings.append("Tool description could be more detailed")
            
            is_valid = len(errors) == 0
            
            return ToolValidationResult(
                is_valid=is_valid,
                tool_id=tool.id,
                errors=errors,
                warnings=warnings,
                generated_code=tool.cypher_template,
                safety_score=safety_score
            )
            
        except Exception as e:
            logger.error(f"Tool validation failed: {e}")
            return ToolValidationResult(
                is_valid=False,
                tool_id=tool.id,
                errors=[f"Validation failed: {str(e)}"],
                warnings=[],
                generated_code=tool.cypher_template,
                safety_score=0.1
            )
    
    def register_tool(self, tool: DynamicTool) -> DynamicToolResponse:
        """Register tool in Neo4j and active registry"""
        try:
            # Store in Neo4j
            query = """
            CREATE (dt:DynamicTool {
                id: $id,
                name: $name,
                description: $description,
                tool_type: $tool_type,
                parameters: $parameters,
                cypher_template: $cypher_template,
                python_code: $python_code,
                created_by: $created_by,
                created_at: $created_at,
                updated_at: $updated_at,
                status: $status,
                usage_count: $usage_count,
                confidence: $confidence,
                success_rate: $success_rate,
                tags: $tags
            })
            WITH dt
            MATCH (u:UserProfile {user_id: $created_by})
            CREATE (u)-[:CREATED_TOOL]->(dt)
            RETURN dt.id as tool_id
            """
            
            result = self.db.execute_query(query, {
                "id": tool.id,
                "name": tool.name,
                "description": tool.description,
                "tool_type": tool.tool_type.value,
                "parameters": json.dumps(tool.parameters),
                "cypher_template": tool.cypher_template,
                "python_code": tool.python_code,
                "created_by": tool.created_by,
                "created_at": tool.created_at,
                "updated_at": tool.updated_at,
                "status": tool.status.value,
                "usage_count": tool.usage_count,
                "confidence": tool.confidence,
                "success_rate": tool.success_rate,
                "tags": tool.tags
            })
            
            # Update status to active in database
            update_query = """
            MATCH (dt:DynamicTool {id: $tool_id})
            SET dt.status = 'active'
            """
            self.db.execute_query(update_query, {"tool_id": tool.id})
            
            # Add to active registry
            tool.status = ToolStatus.ACTIVE
            self.active_tools[tool.id] = tool
            
            logger.info(f"Registered dynamic tool: {tool.name} ({tool.id})")
            
            return DynamicToolResponse(
                success=True,
                message=f"Successfully registered tool '{tool.name}'",
                tool=tool
            )
            
        except Exception as e:
            logger.error(f"Failed to register tool: {e}")
            return DynamicToolResponse(
                success=False,
                message="Failed to register tool",
                error=str(e)
            )
    
    def get_tool(self, tool_id: str) -> Optional[DynamicTool]:
        """Get a dynamic tool by ID"""
        return self.active_tools.get(tool_id)
    
    def list_user_tools(self, user_id: str) -> List[DynamicTool]:
        """List all tools created by a user"""
        return [tool for tool in self.active_tools.values() if tool.created_by == user_id]
    
    def execute_dynamic_tool(self, tool_id: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a dynamic tool with given parameters"""
        tool = self.get_tool(tool_id)
        if not tool:
            raise Exception(f"Tool {tool_id} not found")
            
        try:
            # Prepare parameters for Cypher execution
            cypher_params = parameters.copy()
            
            # Analyze what parameters the Cypher template expects
            required_params = set(re.findall(r'\$([a-zA-Z_][a-zA-Z0-9_]*)', tool.cypher_template))
            
            # Auto-generate missing parameters
            for param in required_params:
                if param not in cypher_params:
                    if param == 'embedding':
                        # Generate embedding from name + description
                        text_parts = []
                        for field in ['name', 'description', 'task_name', 'task_description']:
                            if field in cypher_params:
                                text_parts.append(str(cypher_params[field]))
                        if text_parts:
                            embedding = self.embedding_service.generate_embedding(' '.join(text_parts))
                            cypher_params['embedding'] = embedding
                    elif param.endswith('_id') and param != 'project_id':
                        # Generate UUID for entity IDs
                        cypher_params[param] = str(uuid.uuid4())
                    elif param in ['due_date'] and param not in cypher_params:
                        # Set optional parameters to None if not provided
                        cypher_params[param] = None
            
            # Handle parameter name variations (e.g., task_name -> name)
            if 'task_name' in cypher_params and 'name' not in cypher_params:
                cypher_params['name'] = cypher_params['task_name']
            if 'task_description' in cypher_params and 'description' not in cypher_params:
                cypher_params['description'] = cypher_params['task_description']
            
            logger.info(f"Executing tool {tool.name} with parameters: {list(cypher_params.keys())}")
            
            # Execute the tool's Cypher query
            result = self.db.execute_query(tool.cypher_template, cypher_params)
            
            # Update tool usage statistics
            self._update_tool_usage(tool_id, success=True)
            
            return {
                "success": True,
                "result": result,
                "tool_name": tool.name
            }
            
        except Exception as e:
            logger.error(f"Dynamic tool execution failed: {e}")
            self._update_tool_usage(tool_id, success=False)
            raise Exception(f"Tool execution failed: {str(e)}")
    
    def _update_tool_usage(self, tool_id: str, success: bool):
        """Update tool usage statistics"""
        try:
            query = """
            MATCH (dt:DynamicTool {id: $tool_id})
            SET dt.usage_count = dt.usage_count + 1,
                dt.success_rate = CASE 
                    WHEN $success THEN dt.success_rate 
                    ELSE dt.success_rate * 0.95 
                END,
                dt.updated_at = datetime()
            """
            
            self.db.execute_query(query, {
                "tool_id": tool_id,
                "success": success
            })
            
            # Update in-memory registry
            if tool_id in self.active_tools:
                self.active_tools[tool_id].usage_count += 1
                if not success:
                    self.active_tools[tool_id].success_rate *= 0.95
                    
        except Exception as e:
            logger.error(f"Failed to update tool usage: {e}")

# Global dynamic tool generator instance
dynamic_tool_generator: Optional[DynamicToolGenerator] = None

def get_dynamic_tool_generator() -> DynamicToolGenerator:
    """Get or create dynamic tool generator singleton"""
    global dynamic_tool_generator
    if dynamic_tool_generator is None:
        dynamic_tool_generator = DynamicToolGenerator()
    return dynamic_tool_generator