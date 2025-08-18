"""
User Learning Models
Pydantic models for tracking user behavior, preferences, and learning patterns.
"""

from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum

class FeedbackType(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    CORRECTION = "correction"
    PREFERENCE = "preference"

class InteractionType(str, Enum):
    PROJECT_CREATION = "project_creation"
    PROCESS_CREATION = "process_creation"
    SEARCH_QUERY = "search_query"
    GENERAL_CHAT = "general_chat"
    TASK_COMPLETION = "task_completion"

class UserProfile(BaseModel):
    user_id: str
    name: str
    role: str  # e.g., "project_manager", "engineer", "developer"
    preferences: Dict[str, Any] = {}
    communication_style: str = "detailed"  # "brief", "detailed", "technical"
    created_at: datetime
    updated_at: datetime
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "carlos_roque",
                "name": "Carlos Roque",
                "role": "renewable_energy_manager",
                "preferences": {
                    "project_naming": "descriptive_with_location",
                    "process_detail_level": "comprehensive",
                    "confirmation_required": True,
                    "preferred_units": "MW",
                    "default_owner_format": "company_name"
                },
                "communication_style": "detailed"
            }
        }

class UserFeedback(BaseModel):
    id: str
    user_id: str
    session_id: str
    feedback_type: FeedbackType
    interaction_type: InteractionType
    original_request: str
    agent_response: str
    user_feedback: str
    suggested_improvement: Optional[str] = None
    context: Dict[str, Any] = {}
    timestamp: datetime
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "feedback_001",
                "user_id": "carlos_roque", 
                "session_id": "session_123",
                "feedback_type": "correction",
                "interaction_type": "project_creation",
                "original_request": "create solar project in Texas",
                "agent_response": "Created Solar Project with description...",
                "user_feedback": "The name should be more specific, include capacity",
                "suggested_improvement": "Solar Farm Texas 500MW",
                "context": {"project_id": "solar-project-abc123"}
            }
        }

class LearningPattern(BaseModel):
    id: str
    user_id: str
    pattern_type: str  # e.g., "naming_convention", "process_preference", "detail_level"
    pattern_description: str
    examples: List[Dict[str, Any]]
    confidence_score: float  # 0.0 to 1.0
    frequency: int  # How often this pattern appears
    last_observed: datetime
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "pattern_001",
                "user_id": "carlos_roque",
                "pattern_type": "project_naming_convention",
                "pattern_description": "User prefers project names with technology type, location, and capacity",
                "examples": [
                    {"input": "solar project in texas", "preferred": "Solar Farm Texas 500MW"},
                    {"input": "wind project montana", "preferred": "Wind Farm Montana 200MW"}
                ],
                "confidence_score": 0.85,
                "frequency": 5
            }
        }

class ConversationInsight(BaseModel):
    id: str
    user_id: str
    session_id: str
    insight_type: str  # e.g., "workflow_preference", "terminology_usage", "error_pattern"
    description: str
    supporting_data: Dict[str, Any]
    actionable_recommendation: str
    timestamp: datetime
    
class AdaptationRule(BaseModel):
    id: str
    user_id: str
    rule_type: str  # e.g., "response_format", "default_values", "validation_rules"
    condition: str  # When to apply this rule
    action: str  # What to do
    parameters: Dict[str, Any]
    active: bool = True
    created_from_feedback: bool = False
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "rule_001",
                "user_id": "carlos_roque",
                "rule_type": "default_project_values",
                "condition": "when creating solar projects in Texas",
                "action": "auto_suggest_capacity_and_owner",
                "parameters": {
                    "suggested_capacity_range": "500-1000MW",
                    "default_owner": "GreenTech Solutions",
                    "require_environmental_impact": True
                }
            }
        }

# Request Models for Learning API

class CollectFeedbackRequest(BaseModel):
    session_id: str
    feedback_type: FeedbackType
    interaction_type: InteractionType
    original_request: str
    agent_response: str
    user_feedback: str
    suggested_improvement: Optional[str] = None
    context: Dict[str, Any] = {}

class UpdatePreferencesRequest(BaseModel):
    preferences: Dict[str, Any]
    communication_style: Optional[str] = None
    
class LearningInsightRequest(BaseModel):
    insight_type: str
    description: str
    supporting_data: Dict[str, Any]
    actionable_recommendation: str

# Response Models

class LearningResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Any] = None
    error: Optional[str] = None
    learned_insights: List[str] = []