"""
Domain Models for AI Agent with Neo4j
Pydantic models representing the core business entities.
"""

from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"

class ProcessStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

# Core Domain Models

class Project(BaseModel):
    id: str
    name: str
    description: str
    owner: str
    created_at: datetime
    embedding: Optional[List[float]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "solar-farm-ny",
                "name": "Solar Farm NY",
                "description": "Large-scale solar photovoltaic installation in upstate New York",
                "owner": "renewable-energy-corp",
                "created_at": "2024-01-15T10:30:00Z"
            }
        }

class ProcessTemplate(BaseModel):
    id: str
    name: str
    description: str
    owner: str
    embedding: Optional[List[float]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "interconnection-process",
                "name": "Grid Interconnection Process",
                "description": "Standard process for connecting renewable energy projects to the electrical grid",
                "owner": "grid-operations"
            }
        }

class ProcessVersion(BaseModel):
    id: str
    template_id: str
    version_number: int
    summary: str
    created_at: datetime
    is_latest: bool = True
    embedding: Optional[List[float]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "interconnection-process-v2",
                "template_id": "interconnection-process",
                "version_number": 2,
                "summary": "Updated interconnection process with expedited review for smaller projects",
                "created_at": "2024-01-15T10:30:00Z",
                "is_latest": True
            }
        }

class TaskTemplate(BaseModel):
    id: str
    name: str
    description: str
    acceptance: str
    embedding: Optional[List[float]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "submit-application",
                "name": "Submit Interconnection Application",
                "description": "Complete and submit the formal application for grid interconnection",
                "acceptance": "Application submitted and acknowledged by utility company"
            }
        }

class ProcessInstance(BaseModel):
    id: str
    process_version_id: str
    project_id: str
    status: ProcessStatus
    created_at: datetime
    completed_at: Optional[datetime] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "solar-farm-ny-interconnection-001",
                "process_version_id": "interconnection-process-v2",
                "project_id": "solar-farm-ny",
                "status": "active",
                "created_at": "2024-01-15T10:30:00Z"
            }
        }

class TaskInstance(BaseModel):
    id: str
    task_template_id: str
    process_instance_id: str
    status: TaskStatus
    assignee: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "solar-farm-ny-submit-app-001",
                "task_template_id": "submit-application",
                "process_instance_id": "solar-farm-ny-interconnection-001",
                "status": "in_progress",
                "assignee": "john.doe@renewable-energy-corp.com",
                "created_at": "2024-01-15T10:30:00Z",
                "started_at": "2024-01-15T11:00:00Z"
            }
        }

# Request/Response Models

class CreateProjectRequest(BaseModel):
    name: str
    description: str
    owner: str

class CreateProcessTemplateRequest(BaseModel):
    name: str
    description: str
    owner: str
    tasks: List[Dict[str, str]]  # List of task definitions

class AttachProcessRequest(BaseModel):
    project_id: str
    template_id: str

class SemanticSearchRequest(BaseModel):
    query: str
    labels: List[str] = ["Project", "ProcessTemplate", "ProcessVersion", "TaskTemplate"]
    limit: int = 5

class SemanticSearchResult(BaseModel):
    id: str
    label: str
    name: str
    description: str
    score: float
    metadata: Dict[str, Any] = {}

# Agent Tool Responses

class ToolResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Any] = None
    error: Optional[str] = None

class ProjectListResponse(ToolResponse):
    data: Optional[List[Project]] = None

class ProcessListResponse(ToolResponse):
    data: Optional[List[ProcessTemplate]] = None

class SearchResponse(ToolResponse):
    data: Optional[List[SemanticSearchResult]] = None