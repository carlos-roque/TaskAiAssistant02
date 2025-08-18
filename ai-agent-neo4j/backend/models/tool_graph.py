"""
Tool Graph Models
Enhanced tool management with dependencies, categories, and smart discovery.
"""

from enum import Enum
from typing import Dict, Any, List, Optional, Set
from pydantic import BaseModel, Field
from datetime import datetime

class ToolCategory(str, Enum):
    """Tool categories for organization"""
    PROJECT_MANAGEMENT = "project_management"
    TASK_MANAGEMENT = "task_management"
    PROCESS_MANAGEMENT = "process_management"
    USER_MANAGEMENT = "user_management"
    SEARCH_ANALYTICS = "search_analytics"
    DATA_IMPORT_EXPORT = "data_import_export"
    REPORTING = "reporting"
    AUTOMATION = "automation"

class ToolComplexity(str, Enum):
    """Tool complexity levels"""
    SIMPLE = "simple"        # Single entity operations
    MODERATE = "moderate"    # Multiple entities, simple relationships
    COMPLEX = "complex"      # Complex workflows, multiple dependencies

class DependencyType(str, Enum):
    """Types of tool dependencies"""
    REQUIRES_ENTITY = "requires_entity"        # Needs specific entity to exist
    REQUIRES_TOOL = "requires_tool"            # Needs another tool to be available
    CREATES_ENTITY = "creates_entity"          # Creates entities for other tools
    MODIFIES_ENTITY = "modifies_entity"        # Modifies existing entities
    SIMILAR_FUNCTIONALITY = "similar_functionality"  # Similar to another tool

class ToolDependency(BaseModel):
    """Represents a dependency between tools or entities"""
    dependency_type: DependencyType
    target_type: str  # Tool name or Entity type (e.g., "Project", "create_project")
    target_id: Optional[str] = None  # Specific target ID if needed
    description: str
    is_required: bool = True
    validation_query: Optional[str] = None  # Cypher to validate dependency

class ToolCapability(BaseModel):
    """What a tool can do"""
    action_verb: str  # create, read, update, delete, search, list
    target_entity: str  # Project, Task, Process, etc.
    description: str
    parameters_required: List[str]
    parameters_optional: List[str] = []

class ToolMetadata(BaseModel):
    """Enhanced metadata for tools"""
    category: ToolCategory
    complexity: ToolComplexity
    capabilities: List[ToolCapability]
    dependencies: List[ToolDependency] = []
    keywords: List[str] = []  # For better search
    aliases: List[str] = []   # Alternative names
    use_cases: List[str] = [] # Common usage scenarios
    prerequisites: List[str] = []  # What user needs before using
    
class EnhancedDynamicTool(BaseModel):
    """Enhanced version of DynamicTool with graph capabilities"""
    # Core tool properties
    id: str
    name: str
    description: str
    tool_type: str
    parameters: Dict[str, str]
    cypher_template: str
    python_code: Optional[str] = None
    
    # Enhanced properties
    metadata: ToolMetadata
    created_by: str
    created_at: datetime
    updated_at: datetime
    status: str = "active"
    
    # Usage statistics
    usage_count: int = 0
    success_rate: float = 1.0
    average_execution_time: float = 0.0
    last_used: Optional[datetime] = None
    
    # Graph relationships
    embedding: Optional[List[float]] = None
    semantic_similarity_threshold: float = 0.8

class ToolSearchRequest(BaseModel):
    """Request for finding tools"""
    user_query: str
    context: Optional[str] = None
    available_entities: Optional[List[str]] = None  # What entities exist for user
    category_filter: Optional[List[ToolCategory]] = None
    complexity_filter: Optional[List[ToolComplexity]] = None
    include_similar: bool = True
    max_results: int = 10

class ToolSearchResult(BaseModel):
    """Result of tool search"""
    tool: EnhancedDynamicTool
    relevance_score: float
    match_reason: str
    dependency_status: str  # "ready", "missing_dependencies", "partial"
    missing_dependencies: List[str] = []
    suggested_prerequisites: List[str] = []

class ToolGraph(BaseModel):
    """Represents the complete tool ecosystem"""
    tools: Dict[str, EnhancedDynamicTool]
    categories: Dict[ToolCategory, List[str]]  # Category -> tool IDs
    dependency_matrix: Dict[str, List[str]]   # Tool ID -> dependent tool IDs
    entity_tool_map: Dict[str, List[str]]     # Entity type -> tools that work with it
    
class ToolWorkflow(BaseModel):
    """Represents a sequence of tools to accomplish a goal"""
    workflow_id: str
    name: str
    description: str
    steps: List[Dict[str, Any]]  # Each step has tool_id, parameters, conditions
    prerequisites: List[str]
    estimated_duration: Optional[int] = None  # in minutes
    success_rate: float = 1.0

# Tool graph schema for Neo4j
TOOL_GRAPH_SCHEMA = {
    "nodes": {
        "ToolNode": {
            "properties": [
                "id", "name", "description", "tool_type", "category", 
                "complexity", "status", "created_by", "created_at",
                "usage_count", "success_rate", "embedding"
            ],
            "required": ["id", "name", "tool_type", "category"]
        },
        "ToolCapability": {
            "properties": [
                "id", "action_verb", "target_entity", "description"
            ],
            "required": ["action_verb", "target_entity"]
        },
        "EntityType": {
            "properties": [
                "name", "description", "schema_fields", "creation_tools", "modification_tools"
            ],
            "required": ["name"]
        },
        "ToolCategory": {
            "properties": [
                "name", "description", "parent_category"
            ],
            "required": ["name"]
        }
    },
    "relationships": {
        "HAS_CAPABILITY": {
            "from": "ToolNode",
            "to": "ToolCapability",
            "properties": []
        },
        "REQUIRES_ENTITY": {
            "from": "ToolNode", 
            "to": "EntityType",
            "properties": ["is_required", "validation_query"]
        },
        "CREATES_ENTITY": {
            "from": "ToolNode",
            "to": "EntityType", 
            "properties": ["fields_created"]
        },
        "MODIFIES_ENTITY": {
            "from": "ToolNode",
            "to": "EntityType",
            "properties": ["fields_modified"]
        },
        "DEPENDS_ON_TOOL": {
            "from": "ToolNode",
            "to": "ToolNode",
            "properties": ["dependency_type", "is_required"]
        },
        "SIMILAR_TO": {
            "from": "ToolNode",
            "to": "ToolNode", 
            "properties": ["similarity_score", "difference_description"]
        },
        "BELONGS_TO_CATEGORY": {
            "from": "ToolNode",
            "to": "ToolCategory",
            "properties": []
        },
        "PART_OF_WORKFLOW": {
            "from": "ToolNode",
            "to": "ToolWorkflow",
            "properties": ["step_number", "conditions"]
        }
    }
}