"""
Project Management Tools for AI Agent
Implementation of core tools for managing projects, processes, and tasks.
"""

import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
import logging

from database.connection import get_neo4j_connection
from app.embedding import get_embedding_service
from models.domain import (
    Project, ProcessTemplate, TaskTemplate, ProcessInstance,
    CreateProjectRequest, CreateProcessTemplateRequest, AttachProcessRequest,
    SemanticSearchRequest, SemanticSearchResult,
    ToolResponse, ProjectListResponse, ProcessListResponse, SearchResponse
)

logger = logging.getLogger(__name__)

class ProjectTools:
    def __init__(self):
        self.db = get_neo4j_connection()
        self.embedding_service = get_embedding_service()
    
    def create_project(self, request: CreateProjectRequest) -> ToolResponse:
        """Create a new project with embedding"""
        try:
            project_id = f"{request.name.lower().replace(' ', '-')}-{str(uuid.uuid4())[:8]}"
            
            # Generate embedding
            embedding = self.embedding_service.embed_entity_text(
                request.name, 
                request.description
            )
            
            # Create project in Neo4j
            query = """
            CREATE (p:Project {
                id: $id,
                name: $name,
                description: $description,
                owner: $owner,
                created_at: datetime(),
                embedding: $embedding
            })
            RETURN p
            """
            
            parameters = {
                "id": project_id,
                "name": request.name,
                "description": request.description,
                "owner": request.owner,
                "embedding": embedding
            }
            
            result = self.db.execute_query(query, parameters)
            
            if result:
                logger.info(f"Created project: {project_id}")
                return ToolResponse(
                    success=True,
                    message=f"Successfully created project '{request.name}'",
                    data={"project_id": project_id}
                )
            else:
                return ToolResponse(
                    success=False,
                    message="Failed to create project",
                    error="No result returned from database"
                )
                
        except Exception as e:
            logger.error(f"Failed to create project: {e}")
            return ToolResponse(
                success=False,
                message="Failed to create project",
                error=str(e)
            )
    
    def list_projects(self) -> ProjectListResponse:
        """List all projects"""
        try:
            query = """
            MATCH (p:Project)
            RETURN p.id as id, p.name as name, p.description as description, 
                   p.owner as owner, p.created_at as created_at
            ORDER BY p.created_at DESC
            """
            
            results = self.db.execute_query(query)
            
            projects = []
            for record in results:
                # Convert Neo4j datetime to Python datetime
                created_at = record['created_at']
                if hasattr(created_at, 'to_native'):
                    created_at = created_at.to_native()
                
                project = Project(
                    id=record['id'],
                    name=record['name'],
                    description=record['description'],
                    owner=record['owner'],
                    created_at=created_at
                )
                projects.append(project)
            
            return ProjectListResponse(
                success=True,
                message=f"Found {len(projects)} projects",
                data=projects
            )
            
        except Exception as e:
            logger.error(f"Failed to list projects: {e}")
            return ProjectListResponse(
                success=False,
                message="Failed to list projects",
                error=str(e)
            )
    
    def create_process_template(self, request: CreateProcessTemplateRequest) -> ToolResponse:
        """Create a new process template with tasks"""
        try:
            template_id = f"{request.name.lower().replace(' ', '-')}-{str(uuid.uuid4())[:8]}"
            
            # Generate embedding for template
            template_embedding = self.embedding_service.embed_entity_text(
                request.name,
                request.description
            )
            
            # Create transaction to create template and tasks
            def create_template_tx(tx):
                # Create process template
                template_query = """
                CREATE (pt:ProcessTemplate {
                    id: $id,
                    name: $name,
                    description: $description,
                    owner: $owner,
                    embedding: $embedding
                })
                RETURN pt
                """
                
                tx.run(template_query, {
                    "id": template_id,
                    "name": request.name,
                    "description": request.description,
                    "owner": request.owner,
                    "embedding": template_embedding
                })
                
                # Create task templates
                for i, task in enumerate(request.tasks):
                    task_id = f"{template_id}-task-{i+1}"
                    task_embedding = self.embedding_service.embed_entity_text(
                        task.get("name", ""),
                        task.get("description", "")
                    )
                    
                    task_query = """
                    CREATE (tt:TaskTemplate {
                        id: $task_id,
                        name: $name,
                        description: $description,
                        acceptance: $acceptance,
                        embedding: $embedding
                    })
                    WITH tt
                    MATCH (pt:ProcessTemplate {id: $template_id})
                    CREATE (pt)-[:HAS_TASK_TEMPLATE]->(tt)
                    """
                    
                    tx.run(task_query, {
                        "task_id": task_id,
                        "template_id": template_id,
                        "name": task.get("name", ""),
                        "description": task.get("description", ""),
                        "acceptance": task.get("acceptance", ""),
                        "embedding": task_embedding
                    })
                
                return template_id
            
            result_id = self.db.execute_transaction(create_template_tx)
            
            logger.info(f"Created process template: {result_id}")
            return ToolResponse(
                success=True,
                message=f"Successfully created process template '{request.name}' with {len(request.tasks)} tasks",
                data={"template_id": result_id}
            )
            
        except Exception as e:
            logger.error(f"Failed to create process template: {e}")
            return ToolResponse(
                success=False,
                message="Failed to create process template",
                error=str(e)
            )
    
    def list_processes(self, project_id: Optional[str] = None) -> ProcessListResponse:
        """List process templates, optionally filtered by project"""
        try:
            if project_id:
                query = """
                MATCH (p:Project {id: $project_id})-[:USES_PROCESS_VERSION]->(pv:ProcessVersion)
                -[:VERSION_OF]->(pt:ProcessTemplate)
                RETURN DISTINCT pt.id as id, pt.name as name, pt.description as description, 
                       pt.owner as owner
                ORDER BY pt.name
                """
                parameters = {"project_id": project_id}
            else:
                query = """
                MATCH (pt:ProcessTemplate)
                RETURN pt.id as id, pt.name as name, pt.description as description, 
                       pt.owner as owner
                ORDER BY pt.name
                """
                parameters = {}
            
            results = self.db.execute_query(query, parameters)
            
            processes = []
            for record in results:
                process = ProcessTemplate(
                    id=record['id'],
                    name=record['name'],
                    description=record['description'],
                    owner=record['owner']
                )
                processes.append(process)
            
            return ProcessListResponse(
                success=True,
                message=f"Found {len(processes)} process templates",
                data=processes
            )
            
        except Exception as e:
            logger.error(f"Failed to list processes: {e}")
            return ProcessListResponse(
                success=False,
                message="Failed to list processes",
                error=str(e)
            )
    
    def semantic_search(self, request: SemanticSearchRequest) -> SearchResponse:
        """Perform semantic search using vector similarity"""
        try:
            # Generate embedding for search query
            query_embedding = self.embedding_service.generate_embedding(request.query)
            if not query_embedding:
                return SearchResponse(
                    success=False,
                    message="Failed to generate query embedding",
                    error="Embedding service unavailable"
                )
            
            # Build search query for each label
            results = []
            
            for label in request.labels:
                if label == "Project":
                    search_query = """
                    CALL db.index.vector.queryNodes('project_embeddings', $limit, $query_embedding)
                    YIELD node, score
                    WHERE node:Project
                    RETURN 'Project' as label, node.id as id, node.name as name, 
                           node.description as description, score,
                           {owner: node.owner, created_at: toString(node.created_at)} as metadata
                    """
                elif label == "ProcessTemplate":
                    search_query = """
                    CALL db.index.vector.queryNodes('process_template_embeddings', $limit, $query_embedding)
                    YIELD node, score
                    WHERE node:ProcessTemplate
                    RETURN 'ProcessTemplate' as label, node.id as id, node.name as name, 
                           node.description as description, score,
                           {owner: node.owner} as metadata
                    """
                elif label == "TaskTemplate":
                    search_query = """
                    CALL db.index.vector.queryNodes('task_template_embeddings', $limit, $query_embedding)
                    YIELD node, score
                    WHERE node:TaskTemplate
                    RETURN 'TaskTemplate' as label, node.id as id, node.name as name, 
                           node.description as description, score,
                           {acceptance: node.acceptance} as metadata
                    """
                else:
                    continue
                
                try:
                    search_results = self.db.execute_query(search_query, {
                        "query_embedding": query_embedding,
                        "limit": request.limit
                    })
                    
                    for record in search_results:
                        result = SemanticSearchResult(
                            id=record['id'],
                            label=record['label'],
                            name=record['name'],
                            description=record['description'],
                            score=record['score'],
                            metadata=record['metadata']
                        )
                        results.append(result)
                        
                except Exception as e:
                    logger.warning(f"Search failed for label {label}: {e}")
                    continue
            
            # Sort by score and limit results
            results.sort(key=lambda x: x.score, reverse=True)
            results = results[:request.limit]
            
            return SearchResponse(
                success=True,
                message=f"Found {len(results)} results for query '{request.query}'",
                data=results
            )
            
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return SearchResponse(
                success=False,
                message="Semantic search failed",
                error=str(e)
            )

# Global tools instance
project_tools: Optional[ProjectTools] = None

def get_project_tools() -> ProjectTools:
    """Get or create project tools singleton"""
    global project_tools
    if project_tools is None:
        project_tools = ProjectTools()
    return project_tools