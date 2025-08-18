"""
Learning Tools for AI Agent
Implementation of user learning, feedback collection, and adaptation mechanisms.
"""

import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
import logging
import json

from database.connection import get_neo4j_connection
from app.embedding import get_embedding_service
from models.learning import (
    UserProfile, UserFeedback, LearningPattern, ConversationInsight, AdaptationRule,
    FeedbackType, InteractionType, CollectFeedbackRequest, UpdatePreferencesRequest,
    LearningResponse
)

logger = logging.getLogger(__name__)

class LearningTools:
    def __init__(self):
        self.db = get_neo4j_connection()
        self.embedding_service = get_embedding_service()
    
    def create_or_update_user_profile(self, user_id: str, name: str, role: str = "user") -> LearningResponse:
        """Create or update user profile"""
        try:
            query = """
            MERGE (u:UserProfile {user_id: $user_id})
            ON CREATE SET 
                u.name = $name,
                u.role = $role,
                u.preferences = {},
                u.communication_style = 'detailed',
                u.created_at = datetime(),
                u.updated_at = datetime()
            ON MATCH SET
                u.name = $name,
                u.role = $role,
                u.updated_at = datetime()
            RETURN u
            """
            
            result = self.db.execute_query(query, {
                "user_id": user_id,
                "name": name,
                "role": role
            })
            
            return LearningResponse(
                success=True,
                message=f"User profile created/updated for {name}",
                data={"user_id": user_id}
            )
            
        except Exception as e:
            logger.error(f"Failed to create/update user profile: {e}")
            return LearningResponse(
                success=False,
                message="Failed to create/update user profile",
                error=str(e)
            )
    
    def collect_feedback(self, user_id: str, request: CollectFeedbackRequest) -> LearningResponse:
        """Collect and store user feedback for learning"""
        try:
            feedback_id = f"feedback-{str(uuid.uuid4())[:8]}"
            
            # Generate embedding for feedback content
            feedback_text = f"{request.user_feedback} {request.suggested_improvement or ''}"
            embedding = self.embedding_service.generate_embedding(feedback_text)
            
            query = """
            CREATE (f:UserFeedback {
                id: $id,
                user_id: $user_id,
                session_id: $session_id,
                feedback_type: $feedback_type,
                interaction_type: $interaction_type,
                original_request: $original_request,
                agent_response: $agent_response,
                user_feedback: $user_feedback,
                suggested_improvement: $suggested_improvement,
                context: $context,
                embedding: $embedding,
                timestamp: datetime()
            })
            WITH f
            MATCH (u:UserProfile {user_id: $user_id})
            CREATE (u)-[:PROVIDED_FEEDBACK]->(f)
            RETURN f
            """
            
            result = self.db.execute_query(query, {
                "id": feedback_id,
                "user_id": user_id,
                "session_id": request.session_id,
                "feedback_type": request.feedback_type.value,
                "interaction_type": request.interaction_type.value,
                "original_request": request.original_request,
                "agent_response": request.agent_response,
                "user_feedback": request.user_feedback,
                "suggested_improvement": request.suggested_improvement,
                "context": json.dumps(request.context),
                "embedding": embedding
            })
            
            # Analyze feedback for patterns
            insights = self._analyze_feedback_for_patterns(user_id, request)
            
            return LearningResponse(
                success=True,
                message="Feedback collected successfully",
                data={"feedback_id": feedback_id},
                learned_insights=insights
            )
            
        except Exception as e:
            logger.error(f"Failed to collect feedback: {e}")
            return LearningResponse(
                success=False,
                message="Failed to collect feedback",
                error=str(e)
            )
    
    def update_user_preferences(self, user_id: str, request: UpdatePreferencesRequest) -> LearningResponse:
        """Update user preferences"""
        try:
            query = """
            MATCH (u:UserProfile {user_id: $user_id})
            SET u.preferences = $preferences,
                u.updated_at = datetime()
            """
            
            if request.communication_style:
                query += ", u.communication_style = $communication_style"
            
            query += " RETURN u"
            
            parameters = {
                "user_id": user_id,
                "preferences": json.dumps(request.preferences)
            }
            
            if request.communication_style:
                parameters["communication_style"] = request.communication_style
            
            result = self.db.execute_query(query, parameters)
            
            return LearningResponse(
                success=True,
                message="User preferences updated successfully",
                data={"user_id": user_id, "preferences": request.preferences}
            )
            
        except Exception as e:
            logger.error(f"Failed to update user preferences: {e}")
            return LearningResponse(
                success=False,
                message="Failed to update user preferences",
                error=str(e)
            )
    
    def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user profile and preferences"""
        try:
            query = """
            MATCH (u:UserProfile {user_id: $user_id})
            RETURN u.name as name, u.role as role, u.preferences as preferences,
                   u.communication_style as communication_style, u.created_at as created_at
            """
            
            result = self.db.execute_query(query, {"user_id": user_id})
            
            if result:
                record = result[0]
                preferences = json.loads(record['preferences']) if record['preferences'] else {}
                return {
                    "user_id": user_id,
                    "name": record['name'],
                    "role": record['role'],
                    "preferences": preferences,
                    "communication_style": record['communication_style']
                }
            return None
            
        except Exception as e:
            logger.error(f"Failed to get user profile: {e}")
            return None
    
    def _analyze_feedback_for_patterns(self, user_id: str, feedback: CollectFeedbackRequest) -> List[str]:
        """Analyze feedback to identify learning patterns"""
        insights = []
        
        try:
            # Pattern 1: Naming convention preferences
            if feedback.interaction_type == InteractionType.PROJECT_CREATION:
                if feedback.suggested_improvement and "name" in feedback.user_feedback.lower():
                    insights.append(f"User prefers specific naming: {feedback.suggested_improvement}")
                    self._update_learning_pattern(
                        user_id, 
                        "project_naming_convention",
                        f"User suggests: {feedback.suggested_improvement}",
                        {"original": feedback.original_request, "suggested": feedback.suggested_improvement}
                    )
            
            # Pattern 2: Detail level preferences
            if "more detail" in feedback.user_feedback.lower():
                insights.append("User prefers more detailed responses")
                self._update_communication_preference(user_id, "detail_level", "comprehensive")
            elif "too much" in feedback.user_feedback.lower() or "simpler" in feedback.user_feedback.lower():
                insights.append("User prefers simpler responses")
                self._update_communication_preference(user_id, "detail_level", "brief")
            
            # Pattern 3: Process preferences
            if feedback.interaction_type == InteractionType.PROCESS_CREATION:
                if "step" in feedback.user_feedback.lower():
                    insights.append("User values step-by-step processes")
                    self._update_learning_pattern(
                        user_id,
                        "process_preference", 
                        "User prefers step-by-step breakdown",
                        {"feedback": feedback.user_feedback}
                    )
            
        except Exception as e:
            logger.error(f"Failed to analyze feedback patterns: {e}")
        
        return insights
    
    def _update_learning_pattern(self, user_id: str, pattern_type: str, description: str, example: Dict[str, Any]):
        """Update or create learning pattern"""
        try:
            pattern_id = f"{user_id}-{pattern_type}"
            
            query = """
            MERGE (p:LearningPattern {id: $id})
            ON CREATE SET
                p.user_id = $user_id,
                p.pattern_type = $pattern_type,
                p.pattern_description = $description,
                p.examples = [$example],
                p.confidence_score = 0.5,
                p.frequency = 1,
                p.last_observed = datetime()
            ON MATCH SET
                p.pattern_description = $description,
                p.examples = p.examples + [$example],
                p.frequency = p.frequency + 1,
                p.confidence_score = CASE 
                    WHEN p.frequency >= 3 THEN 0.9
                    WHEN p.frequency >= 2 THEN 0.7
                    ELSE 0.5
                END,
                p.last_observed = datetime()
            WITH p
            MATCH (u:UserProfile {user_id: $user_id})
            MERGE (u)-[:HAS_LEARNING_PATTERN]->(p)
            """
            
            self.db.execute_query(query, {
                "id": pattern_id,
                "user_id": user_id,
                "pattern_type": pattern_type,
                "description": description,
                "example": json.dumps(example)
            })
            
        except Exception as e:
            logger.error(f"Failed to update learning pattern: {e}")
    
    def _update_communication_preference(self, user_id: str, pref_type: str, value: str):
        """Update specific communication preference"""
        try:
            query = """
            MATCH (u:UserProfile {user_id: $user_id})
            SET u.preferences = coalesce(u.preferences, '{}')
            WITH u, apoc.convert.fromJsonMap(u.preferences) as prefs
            SET u.preferences = apoc.convert.toJson(
                apoc.map.setKey(prefs, $pref_type, $value)
            ),
            u.updated_at = datetime()
            """
            
            self.db.execute_query(query, {
                "user_id": user_id,
                "pref_type": pref_type,
                "value": value
            })
            
        except Exception as e:
            logger.error(f"Failed to update communication preference: {e}")
    
    def get_user_patterns(self, user_id: str) -> List[Dict[str, Any]]:
        """Get learned patterns for a user"""
        try:
            query = """
            MATCH (u:UserProfile {user_id: $user_id})-[:HAS_LEARNING_PATTERN]->(p:LearningPattern)
            RETURN p.pattern_type as type, p.pattern_description as description,
                   p.confidence_score as confidence, p.frequency as frequency,
                   p.examples as examples
            ORDER BY p.confidence_score DESC, p.frequency DESC
            """
            
            results = self.db.execute_query(query, {"user_id": user_id})
            
            patterns = []
            for record in results:
                examples = [json.loads(ex) for ex in record['examples']] if record['examples'] else []
                patterns.append({
                    "type": record['type'],
                    "description": record['description'],
                    "confidence": record['confidence'],
                    "frequency": record['frequency'],
                    "examples": examples
                })
            
            return patterns
            
        except Exception as e:
            logger.error(f"Failed to get user patterns: {e}")
            return []
    
    def get_adaptive_suggestions(self, user_id: str, interaction_type: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Get adaptive suggestions based on learned patterns"""
        try:
            user_profile = self.get_user_profile(user_id)
            patterns = self.get_user_patterns(user_id)
            
            suggestions = {
                "preferences": user_profile.get("preferences", {}) if user_profile else {},
                "communication_style": user_profile.get("communication_style", "detailed") if user_profile else "detailed",
                "patterns": []
            }
            
            # Apply relevant patterns
            for pattern in patterns:
                if pattern["confidence"] > 0.6:  # Only high-confidence patterns
                    if interaction_type == "project_creation" and pattern["type"] == "project_naming_convention":
                        suggestions["patterns"].append({
                            "type": "naming_suggestion",
                            "description": pattern["description"],
                            "examples": pattern["examples"][-2:]  # Last 2 examples
                        })
                    elif interaction_type == "process_creation" and pattern["type"] == "process_preference":
                        suggestions["patterns"].append({
                            "type": "process_guidance",
                            "description": pattern["description"]
                        })
            
            return suggestions
            
        except Exception as e:
            logger.error(f"Failed to get adaptive suggestions: {e}")
            return {"preferences": {}, "communication_style": "detailed", "patterns": []}

# Global learning tools instance
learning_tools: Optional[LearningTools] = None

def get_learning_tools() -> LearningTools:
    """Get or create learning tools singleton"""
    global learning_tools
    if learning_tools is None:
        learning_tools = LearningTools()
    return learning_tools