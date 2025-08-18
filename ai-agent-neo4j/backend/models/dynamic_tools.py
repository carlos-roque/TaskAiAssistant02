"""
Dynamic Tool Models
Pydantic models for dynamic tool learning and generation.
"""

from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum

class ToolStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    DISABLED = "disabled"
    FAILED = "failed"

class ToolType(str, Enum):
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    SEARCH = "search"
    CUSTOM = "custom"

class DynamicTool(BaseModel):
    id: str
    name: str
    description: str
    tool_type: ToolType
    parameters: Dict[str, str]  # parameter_name: type
    cypher_template: str
    python_code: Optional[str] = None
    created_by: str
    created_at: datetime
    updated_at: datetime
    status: ToolStatus = ToolStatus.PENDING
    usage_count: int = 0
    confidence: float = 0.5
    success_rate: float = 1.0
    tags: List[str] = []
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "add_task_to_project",
                "name": "Add Task to Project",
                "description": "Add a new task to an existing project",
                "tool_type": "create",
                "parameters": {
                    "project_id": "string",
                    "task_name": "string", 
                    "task_description": "string"
                },
                "cypher_template": "MATCH (p:Project {id: $project_id}) CREATE (t:TaskTemplate {id: $task_id, name: $task_name, description: $task_description, embedding: $embedding}) CREATE (p)-[:HAS_TASK]->(t) RETURN t",
                "created_by": "carlos",
                "tags": ["project", "task", "management"]
            }
        }

class ToolGenerationRequest(BaseModel):
    functionality_description: str
    expected_parameters: List[str]
    target_entities: List[str]  # Project, ProcessTemplate, etc.
    user_id: str
    examples: Optional[List[str]] = []
    
    class Config:
        json_schema_extra = {
            "example": {
                "functionality_description": "Add tasks to existing projects",
                "expected_parameters": ["project_id", "task_name", "task_description"],
                "target_entities": ["Project", "TaskTemplate"],
                "user_id": "carlos",
                "examples": ["Add 'Site Survey' task to 'Solar Farm Arizona' project"]
            }
        }

class ToolValidationResult(BaseModel):
    is_valid: bool
    tool_id: str
    errors: List[str] = []
    warnings: List[str] = []
    generated_code: str
    safety_score: float = 1.0
    
class ToolExecutionRequest(BaseModel):
    tool_id: str
    parameters: Dict[str, Any]
    user_id: str
    context: Dict[str, Any] = {}

class ToolExecutionResult(BaseModel):
    success: bool
    result: Any = None
    error: Optional[str] = None
    execution_time: float
    tool_id: str

class ToolNeedDetection(BaseModel):
    needs_new_tool: bool
    confidence: float
    tool_name: Optional[str] = None
    functionality: Optional[str] = None
    suggested_parameters: List[str] = []
    similar_existing_tools: List[str] = []

class ToolLearningPattern(BaseModel):
    id: str
    pattern_type: str  # "parameter_usage", "workflow_pattern", "entity_relationship"
    description: str
    frequency: int
    confidence: float
    examples: List[Dict[str, Any]]
    user_id: str
    
# Response Models

class DynamicToolResponse(BaseModel):
    success: bool
    message: str
    tool: Optional[DynamicTool] = None
    error: Optional[str] = None

class ToolListResponse(BaseModel):
    success: bool
    tools: List[DynamicTool]
    total_count: int
    user_id: str