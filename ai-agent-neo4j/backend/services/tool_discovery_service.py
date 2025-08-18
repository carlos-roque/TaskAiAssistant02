"""
Tool Discovery Service
Intelligent tool search and recommendation system using graph-based approach.
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import json
import re

from database.connection import get_neo4j_connection
from app.embedding import get_embedding_service
from models.tool_graph import (
    ToolSearchRequest, ToolSearchResult, EnhancedDynamicTool,
    ToolCategory, ToolComplexity, ToolDependency, DependencyType,
    ToolCapability, ToolMetadata
)

logger = logging.getLogger(__name__)

class ToolDiscoveryService:
    """Enhanced tool discovery with graph-based search and dependency analysis"""
    
    def __init__(self):
        self.db = get_neo4j_connection()
        self.embedding_service = get_embedding_service()
        
    def search_tools(self, request: ToolSearchRequest, user_id: str) -> List[ToolSearchResult]:
        """
        Intelligent tool search using multiple strategies:
        1. Semantic similarity
        2. Keyword matching
        3. Capability matching
        4. Dependency analysis
        """
        try:
            # Generate embedding for user query
            query_embedding = self.embedding_service.generate_embedding(request.user_query)
            
            # Get available entities for dependency checking
            available_entities = self._get_user_entities(user_id) if not request.available_entities else request.available_entities
            
            # Multi-strategy search
            results = []
            
            # 1. Semantic search
            semantic_results = self._semantic_search(query_embedding, request)
            results.extend(semantic_results)
            
            # 2. Capability-based search
            capability_results = self._capability_search(request)
            results.extend(capability_results)
            
            # 3. Keyword search
            keyword_results = self._keyword_search(request)
            results.extend(keyword_results)
            
            # Remove duplicates and merge scores
            merged_results = self._merge_search_results(results)
            
            # Analyze dependencies for each result
            final_results = []
            for result in merged_results:
                dependency_analysis = self._analyze_tool_dependencies(
                    result.tool, available_entities, user_id
                )
                result.dependency_status = dependency_analysis["status"]
                result.missing_dependencies = dependency_analysis["missing"]
                result.suggested_prerequisites = dependency_analysis["suggestions"]
                final_results.append(result)
            
            # Sort by relevance and dependency readiness
            final_results.sort(key=lambda x: (
                x.dependency_status == "ready",  # Ready tools first
                x.relevance_score
            ), reverse=True)
            
            return final_results[:request.max_results]
            
        except Exception as e:
            logger.error(f"Tool search failed: {e}")
            return []
    
    def _semantic_search(self, query_embedding: List[float], request: ToolSearchRequest) -> List[ToolSearchResult]:
        """Search tools using semantic similarity"""
        try:
            # Build filter conditions
            filter_conditions = []
            if request.category_filter:
                categories = [cat.value for cat in request.category_filter]
                filter_conditions.append(f"tool.category IN {categories}")
            
            if request.complexity_filter:
                complexities = [comp.value for comp in request.complexity_filter]
                filter_conditions.append(f"tool.complexity IN {complexities}")
            
            where_clause = "WHERE " + " AND ".join(filter_conditions) if filter_conditions else ""
            
            query = f"""
            MATCH (tool:ToolNode {{status: 'active'}})
            {where_clause}
            WITH tool, 
                 gds.similarity.cosine(tool.embedding, $query_embedding) AS similarity
            WHERE similarity > 0.6
            RETURN tool.id as id, tool.name as name, tool.description as description,
                   tool.tool_type as tool_type, tool.category as category,
                   tool.complexity as complexity, tool.parameters as parameters,
                   tool.cypher_template as cypher_template, tool.created_by as created_by,
                   tool.created_at as created_at, tool.updated_at as updated_at,
                   tool.usage_count as usage_count, tool.success_rate as success_rate,
                   similarity
            ORDER BY similarity DESC
            LIMIT 20
            """
            
            results = self.db.execute_query(query, {"query_embedding": query_embedding})
            
            search_results = []
            for record in results:
                tool = self._build_enhanced_tool_from_record(record)
                search_results.append(ToolSearchResult(
                    tool=tool,
                    relevance_score=record['similarity'],
                    match_reason=f"Semantic similarity: {record['similarity']:.3f}",
                    dependency_status="unknown"
                ))
            
            return search_results
            
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return []
    
    def _capability_search(self, request: ToolSearchRequest) -> List[ToolSearchResult]:
        """Search tools by their capabilities"""
        try:
            # Extract action verbs and entities from user query
            query_lower = request.user_query.lower()
            
            # Common action mappings
            action_mappings = {
                'create': ['create', 'add', 'new', 'make'],
                'read': ['list', 'show', 'display', 'get', 'view'],
                'update': ['update', 'modify', 'change', 'edit'],
                'delete': ['delete', 'remove', 'drop'],
                'search': ['search', 'find', 'lookup']
            }
            
            # Entity mappings
            entity_mappings = {
                'Project': ['project', 'projects'],
                'TaskTemplate': ['task', 'tasks'],
                'ProcessTemplate': ['process', 'processes'],
                'UserProfile': ['user', 'users', 'person']
            }
            
            detected_actions = []
            detected_entities = []
            
            for action, keywords in action_mappings.items():
                if any(keyword in query_lower for keyword in keywords):
                    detected_actions.append(action)
            
            for entity, keywords in entity_mappings.items():
                if any(keyword in query_lower for keyword in keywords):
                    detected_entities.append(entity)
            
            if not detected_actions and not detected_entities:
                return []
            
            # Build capability search query
            conditions = []
            if detected_actions:
                conditions.append(f"cap.action_verb IN {detected_actions}")
            if detected_entities:
                conditions.append(f"cap.target_entity IN {detected_entities}")
            
            where_clause = "WHERE " + " AND ".join(conditions)
            
            query = f"""
            MATCH (tool:ToolNode {{status: 'active'}})-[:HAS_CAPABILITY]->(cap:ToolCapability)
            {where_clause}
            WITH tool, cap, 
                 CASE 
                     WHEN cap.action_verb IN $detected_actions AND cap.target_entity IN $detected_entities THEN 1.0
                     WHEN cap.action_verb IN $detected_actions THEN 0.8
                     WHEN cap.target_entity IN $detected_entities THEN 0.7
                     ELSE 0.5
                 END as relevance
            RETURN DISTINCT tool.id as id, tool.name as name, tool.description as description,
                   tool.tool_type as tool_type, tool.category as category,
                   tool.complexity as complexity, tool.parameters as parameters,
                   tool.cypher_template as cypher_template, tool.created_by as created_by,
                   tool.created_at as created_at, tool.updated_at as updated_at,
                   tool.usage_count as usage_count, tool.success_rate as success_rate,
                   MAX(relevance) as max_relevance,
                   COLLECT(cap.action_verb + ' ' + cap.target_entity) as capabilities
            ORDER BY max_relevance DESC
            LIMIT 15
            """
            
            results = self.db.execute_query(query, {
                "detected_actions": detected_actions,
                "detected_entities": detected_entities
            })
            
            search_results = []
            for record in results:
                tool = self._build_enhanced_tool_from_record(record)
                search_results.append(ToolSearchResult(
                    tool=tool,
                    relevance_score=record['max_relevance'],
                    match_reason=f"Capability match: {', '.join(record['capabilities'])}",
                    dependency_status="unknown"
                ))
            
            return search_results
            
        except Exception as e:
            logger.error(f"Capability search failed: {e}")
            return []
    
    def _keyword_search(self, request: ToolSearchRequest) -> List[ToolSearchResult]:
        """Search tools by keywords in name, description, and metadata"""
        try:
            # Extract keywords from user query
            keywords = re.findall(r'\b\w+\b', request.user_query.lower())
            keywords = [k for k in keywords if len(k) > 2]  # Filter short words
            
            if not keywords:
                return []
            
            query = """
            MATCH (tool:ToolNode {status: 'active'})
            WITH tool,
                 REDUCE(score = 0, keyword IN $keywords |
                     score + 
                     CASE WHEN toLower(tool.name) CONTAINS keyword THEN 2 ELSE 0 END +
                     CASE WHEN toLower(tool.description) CONTAINS keyword THEN 1 ELSE 0 END
                 ) as keyword_score
            WHERE keyword_score > 0
            RETURN tool.id as id, tool.name as name, tool.description as description,
                   tool.tool_type as tool_type, tool.category as category,
                   tool.complexity as complexity, tool.parameters as parameters,
                   tool.cypher_template as cypher_template, tool.created_by as created_by,
                   tool.created_at as created_at, tool.updated_at as updated_at,
                   tool.usage_count as usage_count, tool.success_rate as success_rate,
                   keyword_score
            ORDER BY keyword_score DESC
            LIMIT 10
            """
            
            results = self.db.execute_query(query, {"keywords": keywords})
            
            search_results = []
            for record in results:
                tool = self._build_enhanced_tool_from_record(record)
                # Normalize score to 0-1 range
                normalized_score = min(record['keyword_score'] / (len(keywords) * 2), 1.0)
                search_results.append(ToolSearchResult(
                    tool=tool,
                    relevance_score=normalized_score,
                    match_reason=f"Keyword match score: {record['keyword_score']}",
                    dependency_status="unknown"
                ))
            
            return search_results
            
        except Exception as e:
            logger.error(f"Keyword search failed: {e}")
            return []
    
    def _merge_search_results(self, results: List[ToolSearchResult]) -> List[ToolSearchResult]:
        """Merge duplicate results and combine scores"""
        tool_results = {}
        
        for result in results:
            tool_id = result.tool.id
            
            if tool_id in tool_results:
                # Combine scores (weighted average)
                existing = tool_results[tool_id]
                combined_score = (existing.relevance_score + result.relevance_score * 0.7) / 1.7
                existing.relevance_score = combined_score
                existing.match_reason += f"; {result.match_reason}"
            else:
                tool_results[tool_id] = result
        
        return list(tool_results.values())
    
    def _analyze_tool_dependencies(self, tool: EnhancedDynamicTool, 
                                 available_entities: List[str], user_id: str) -> Dict[str, Any]:
        """Analyze if tool dependencies are satisfied"""
        try:
            # Check what entities the tool requires
            query = """
            MATCH (tool:ToolNode {id: $tool_id})
            OPTIONAL MATCH (tool)-[req:REQUIRES_ENTITY]->(entity:EntityType)
            OPTIONAL MATCH (tool)-[dep:DEPENDS_ON_TOOL]->(other_tool:ToolNode)
            RETURN 
                COLLECT(DISTINCT {
                    type: 'entity',
                    target: entity.name,
                    required: req.is_required,
                    validation: req.validation_query
                }) as entity_deps,
                COLLECT(DISTINCT {
                    type: 'tool', 
                    target: other_tool.name,
                    required: dep.is_required
                }) as tool_deps
            """
            
            result = self.db.execute_query(query, {"tool_id": tool.id})
            
            if not result:
                return {"status": "ready", "missing": [], "suggestions": []}
            
            record = result[0]
            entity_deps = [dep for dep in record['entity_deps'] if dep['target']]
            tool_deps = [dep for dep in record['tool_deps'] if dep['target']]
            
            missing_dependencies = []
            suggestions = []
            
            # Check entity dependencies
            for dep in entity_deps:
                if dep['required'] and dep['target'] not in available_entities:
                    missing_dependencies.append(f"Requires {dep['target']} entity")
                    suggestions.append(f"Create a {dep['target']} first")
            
            # Check tool dependencies  
            for dep in tool_deps:
                if dep['required']:
                    # Check if dependent tool exists and is available
                    tool_exists = self._check_tool_availability(dep['target'], user_id)
                    if not tool_exists:
                        missing_dependencies.append(f"Requires '{dep['target']}' tool")
                        suggestions.append(f"Enable or create the '{dep['target']}' tool")
            
            if missing_dependencies:
                status = "missing_dependencies"
            elif any(not dep['required'] for dep in entity_deps + tool_deps):
                status = "partial"
            else:
                status = "ready"
            
            return {
                "status": status,
                "missing": missing_dependencies,
                "suggestions": suggestions
            }
            
        except Exception as e:
            logger.error(f"Dependency analysis failed: {e}")
            return {"status": "unknown", "missing": [], "suggestions": []}
    
    def _get_user_entities(self, user_id: str) -> List[str]:
        """Get list of entity types available to user"""
        try:
            query = """
            MATCH (entity)
            WHERE entity.created_by = $user_id OR entity.owner = $user_id
            RETURN DISTINCT labels(entity) as entity_types
            """
            
            results = self.db.execute_query(query, {"user_id": user_id})
            entity_types = set()
            
            for record in results:
                entity_types.update(record['entity_types'])
            
            return list(entity_types)
            
        except Exception as e:
            logger.error(f"Failed to get user entities: {e}")
            return []
    
    def _check_tool_availability(self, tool_name: str, user_id: str) -> bool:
        """Check if a tool is available to the user"""
        try:
            query = """
            MATCH (tool:ToolNode {name: $tool_name, status: 'active'})
            WHERE tool.created_by = $user_id OR tool.created_by = 'system'
            RETURN COUNT(tool) as count
            """
            
            result = self.db.execute_query(query, {
                "tool_name": tool_name,
                "user_id": user_id
            })
            
            return result[0]['count'] > 0 if result else False
            
        except Exception as e:
            logger.error(f"Tool availability check failed: {e}")
            return False
    
    def _build_enhanced_tool_from_record(self, record: Dict[str, Any]) -> EnhancedDynamicTool:
        """Build EnhancedDynamicTool from Neo4j record"""
        # For now, create minimal metadata - this would be enhanced with actual graph data
        metadata = ToolMetadata(
            category=ToolCategory(record.get('category', 'project_management')),
            complexity=ToolComplexity(record.get('complexity', 'simple')),
            capabilities=[],  # Would be loaded from graph
            keywords=[],
            aliases=[],
            use_cases=[],
            prerequisites=[]
        )
        
        return EnhancedDynamicTool(
            id=record['id'],
            name=record['name'],
            description=record['description'],
            tool_type=record['tool_type'],
            parameters=json.loads(record['parameters']) if record['parameters'] else {},
            cypher_template=record['cypher_template'],
            metadata=metadata,
            created_by=record['created_by'],
            created_at=record['created_at'],
            updated_at=record['updated_at'],
            usage_count=record.get('usage_count', 0),
            success_rate=record.get('success_rate', 1.0)
        )
    
    def suggest_tool_workflow(self, user_goal: str, user_id: str) -> List[Dict[str, Any]]:
        """Suggest a sequence of tools to accomplish a user goal"""
        try:
            # This would use AI to analyze the goal and suggest tool sequence
            # For now, implement simple heuristics
            
            goal_lower = user_goal.lower()
            workflow_steps = []
            
            # Example: "Create a project and add tasks to it"
            if "create project" in goal_lower and "add task" in goal_lower:
                workflow_steps = [
                    {"tool": "create_project", "description": "First create the project"},
                    {"tool": "add_task_to_project", "description": "Then add tasks to the project"}
                ]
            
            return workflow_steps
            
        except Exception as e:
            logger.error(f"Workflow suggestion failed: {e}")
            return []

# Global instance
tool_discovery_service: Optional[ToolDiscoveryService] = None

def get_tool_discovery_service() -> ToolDiscoveryService:
    """Get or create tool discovery service singleton"""
    global tool_discovery_service
    if tool_discovery_service is None:
        tool_discovery_service = ToolDiscoveryService()
    return tool_discovery_service