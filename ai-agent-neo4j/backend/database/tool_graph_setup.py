"""
Tool Graph Setup
Creates the enhanced tool graph structure and migrates existing tools.
"""

from neo4j import GraphDatabase
import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, List

from database.connection import get_neo4j_connection
from models.tool_graph import ToolCategory, ToolComplexity, DependencyType

logger = logging.getLogger(__name__)

class ToolGraphSetup:
    """Setup tool graph structure in Neo4j"""
    
    def __init__(self):
        self.db = get_neo4j_connection()
    
    def setup_tool_graph_schema(self):
        """Create tool graph nodes, relationships and constraints"""
        
        # Create constraints for tool graph
        constraints = [
            "CREATE CONSTRAINT tool_node_id_unique IF NOT EXISTS FOR (t:ToolNode) REQUIRE t.id IS UNIQUE",
            "CREATE CONSTRAINT tool_capability_id_unique IF NOT EXISTS FOR (c:ToolCapability) REQUIRE c.id IS UNIQUE",
            "CREATE CONSTRAINT entity_type_name_unique IF NOT EXISTS FOR (e:EntityType) REQUIRE e.name IS UNIQUE",
            "CREATE CONSTRAINT tool_category_name_unique IF NOT EXISTS FOR (c:ToolCategory) REQUIRE c.name IS UNIQUE",
            "CREATE CONSTRAINT tool_workflow_id_unique IF NOT EXISTS FOR (w:ToolWorkflow) REQUIRE w.id IS UNIQUE"
        ]
        
        for constraint in constraints:
            try:
                self.db.execute_query(constraint)
                logger.info(f"✓ Created constraint: {constraint.split('(')[1].split(')')[0]}\")")
            except Exception as e:
                logger.error(f"✗ Failed to create constraint: {e}")
        
        # Create indexes for tool graph
        indexes = [
            "CREATE INDEX tool_node_name_index IF NOT EXISTS FOR (t:ToolNode) ON t.name",
            "CREATE INDEX tool_node_category_index IF NOT EXISTS FOR (t:ToolNode) ON t.category", 
            "CREATE INDEX tool_node_complexity_index IF NOT EXISTS FOR (t:ToolNode) ON t.complexity",
            "CREATE INDEX tool_node_status_index IF NOT EXISTS FOR (t:ToolNode) ON t.status",
            "CREATE INDEX tool_capability_action_index IF NOT EXISTS FOR (c:ToolCapability) ON c.action_verb",
            "CREATE INDEX tool_capability_entity_index IF NOT EXISTS FOR (c:ToolCapability) ON c.target_entity",
            "CREATE INDEX entity_type_name_index IF NOT EXISTS FOR (e:EntityType) ON e.name"
        ]
        
        for index in indexes:
            try:
                self.db.execute_query(index)
                logger.info(f"✓ Created index: {index.split('ON')[1].strip()}")
            except Exception as e:
                logger.error(f"✗ Failed to create index: {e}")
        
        # Create vector index for tool embeddings
        try:
            vector_index_query = """
            CREATE VECTOR INDEX tool_node_embeddings IF NOT EXISTS 
            FOR (t:ToolNode) ON t.embedding 
            OPTIONS {indexConfig: {`vector.dimensions`: 768, `vector.similarity_function`: 'cosine'}}
            """
            self.db.execute_query(vector_index_query)
            logger.info("✓ Created vector index: tool_node_embeddings")
        except Exception as e:
            logger.error(f"✗ Failed to create vector index: {e}")
    
    def create_base_categories(self):
        """Create base tool categories"""
        categories = [
            {
                "name": "project_management",
                "description": "Tools for creating and managing projects",
                "parent_category": None
            },
            {
                "name": "task_management", 
                "description": "Tools for creating and managing tasks",
                "parent_category": None
            },
            {
                "name": "process_management",
                "description": "Tools for creating and managing processes",
                "parent_category": None
            },
            {
                "name": "user_management",
                "description": "Tools for managing users and assignments",
                "parent_category": None
            },
            {
                "name": "search_analytics",
                "description": "Tools for searching and analyzing data",
                "parent_category": None
            },
            {
                "name": "data_import_export",
                "description": "Tools for importing and exporting data",
                "parent_category": None
            },
            {
                "name": "reporting",
                "description": "Tools for generating reports and visualizations",
                "parent_category": None
            },
            {
                "name": "automation",
                "description": "Tools for automating workflows and processes",
                "parent_category": None
            }
        ]
        
        for category in categories:
            try:
                query = """
                MERGE (c:ToolCategory {name: $name})
                SET c.description = $description,
                    c.parent_category = $parent_category,
                    c.created_at = datetime()
                """
                
                self.db.execute_query(query, category)
                logger.info(f"✓ Created category: {category['name']}")
            except Exception as e:
                logger.error(f"✗ Failed to create category {category['name']}: {e}")
    
    def create_base_entity_types(self):
        """Create base entity types with their schemas"""
        entity_types = [
            {
                "name": "Project",
                "description": "Renewable energy project",
                "schema_fields": json.dumps(["id", "name", "description", "owner", "created_at", "embedding"]),
                "creation_tools": json.dumps(["create_project"]),
                "modification_tools": json.dumps(["update_project_status"])
            },
            {
                "name": "TaskTemplate",
                "description": "Template for project tasks",
                "schema_fields": json.dumps(["id", "name", "description", "created_at", "embedding"]),
                "creation_tools": json.dumps(["add_task_to_project"]),
                "modification_tools": json.dumps(["update_task_status"])
            },
            {
                "name": "ProcessTemplate", 
                "description": "Template for project processes",
                "schema_fields": json.dumps(["id", "name", "description", "owner", "created_at", "embedding"]),
                "creation_tools": json.dumps(["create_process_template"]),
                "modification_tools": json.dumps(["update_process_template"])
            },
            {
                "name": "UserProfile",
                "description": "User profile information",
                "schema_fields": json.dumps(["user_id", "name", "role", "created_at"]),
                "creation_tools": json.dumps(["create_user_profile"]),
                "modification_tools": json.dumps(["update_user_profile"])
            }
        ]
        
        for entity_type in entity_types:
            try:
                query = """
                MERGE (e:EntityType {name: $name})
                SET e.description = $description,
                    e.schema_fields = $schema_fields,
                    e.creation_tools = $creation_tools,
                    e.modification_tools = $modification_tools,
                    e.created_at = datetime()
                """
                
                self.db.execute_query(query, entity_type)
                logger.info(f"✓ Created entity type: {entity_type['name']}")
            except Exception as e:
                logger.error(f"✗ Failed to create entity type {entity_type['name']}: {e}")
    
    def migrate_dynamic_tools_to_graph(self):
        """Migrate existing DynamicTool nodes to enhanced ToolNode structure"""
        try:
            # Get existing dynamic tools
            query = """
            MATCH (dt:DynamicTool {status: 'active'})
            RETURN dt.id as id, dt.name as name, dt.description as description,
                   dt.tool_type as tool_type, dt.parameters as parameters,
                   dt.cypher_template as cypher_template, dt.python_code as python_code,
                   dt.created_by as created_by, dt.created_at as created_at,
                   dt.updated_at as updated_at, dt.usage_count as usage_count,
                   dt.success_rate as success_rate, dt.tags as tags
            """
            
            results = self.db.execute_query(query)
            
            for record in results:
                # Determine category based on tool name and type
                category = self._determine_tool_category(record['name'], record['tool_type'])
                complexity = self._determine_tool_complexity(record['cypher_template'])
                
                # Create ToolNode
                tool_node_query = """
                CREATE (t:ToolNode {
                    id: $id,
                    name: $name,
                    description: $description,
                    tool_type: $tool_type,
                    category: $category,
                    complexity: $complexity,
                    parameters: $parameters,
                    cypher_template: $cypher_template,
                    python_code: $python_code,
                    created_by: $created_by,
                    created_at: $created_at,
                    updated_at: $updated_at,
                    status: 'active',
                    usage_count: $usage_count,
                    success_rate: $success_rate,
                    tags: $tags,
                    embedding: null
                })
                """
                
                self.db.execute_query(tool_node_query, {
                    "id": record['id'],
                    "name": record['name'],
                    "description": record['description'],
                    "tool_type": record['tool_type'],
                    "category": category,
                    "complexity": complexity,
                    "parameters": record['parameters'],
                    "cypher_template": record['cypher_template'],
                    "python_code": record['python_code'],
                    "created_by": record['created_by'],
                    "created_at": record['created_at'],
                    "updated_at": record['updated_at'],
                    "usage_count": record['usage_count'] or 0,
                    "success_rate": record['success_rate'] or 1.0,
                    "tags": record['tags'] or []
                })
                
                # Create capabilities for the tool
                self._create_tool_capabilities(record['id'], record['name'], record['tool_type'])
                
                # Create relationships
                self._create_tool_relationships(record['id'], record['name'], category)
                
                logger.info(f"✓ Migrated tool: {record['name']}")
            
        except Exception as e:
            logger.error(f"Tool migration failed: {e}")
    
    def _determine_tool_category(self, tool_name: str, tool_type: str) -> str:
        """Determine tool category based on name and type"""
        name_lower = tool_name.lower()
        
        if "project" in name_lower:
            return "project_management"
        elif "task" in name_lower:
            return "task_management"
        elif "process" in name_lower:
            return "process_management"
        elif "user" in name_lower or "assign" in name_lower:
            return "user_management"
        elif "search" in name_lower or "find" in name_lower:
            return "search_analytics"
        else:
            return "project_management"  # Default
    
    def _determine_tool_complexity(self, cypher_template: str) -> str:
        """Determine tool complexity based on Cypher template"""
        # Count MATCH, CREATE, relationships
        match_count = cypher_template.count("MATCH")
        create_count = cypher_template.count("CREATE")
        relationship_count = cypher_template.count("]->(") + cypher_template.count(")<-[")
        
        complexity_score = match_count + create_count + relationship_count
        
        if complexity_score <= 2:
            return "simple"
        elif complexity_score <= 5:
            return "moderate"
        else:
            return "complex"
    
    def _create_tool_capabilities(self, tool_id: str, tool_name: str, tool_type: str):
        """Create capabilities for a tool"""
        # Extract action and entity from tool name
        name_parts = tool_name.split('_')
        
        action_verb = tool_type  # create, read, update, delete
        target_entity = "Project"  # Default
        
        # Try to extract entity from name
        if "project" in tool_name.lower():
            target_entity = "Project"
        elif "task" in tool_name.lower():
            target_entity = "TaskTemplate"
        elif "process" in tool_name.lower():
            target_entity = "ProcessTemplate"
        elif "user" in tool_name.lower():
            target_entity = "UserProfile"
        
        capability_id = f"{tool_id}_capability_1"
        
        query = """
        MATCH (t:ToolNode {id: $tool_id})
        CREATE (c:ToolCapability {
            id: $capability_id,
            action_verb: $action_verb,
            target_entity: $target_entity,
            description: $description
        })
        CREATE (t)-[:HAS_CAPABILITY]->(c)
        """
        
        self.db.execute_query(query, {
            "tool_id": tool_id,
            "capability_id": capability_id,
            "action_verb": action_verb,
            "target_entity": target_entity,
            "description": f"{action_verb} {target_entity}"
        })
    
    def _create_tool_relationships(self, tool_id: str, tool_name: str, category: str):
        """Create relationships for a tool"""
        try:
            # Link to category
            query = """
            MATCH (t:ToolNode {id: $tool_id})
            MATCH (c:ToolCategory {name: $category})
            CREATE (t)-[:BELONGS_TO_CATEGORY]->(c)
            """
            
            self.db.execute_query(query, {
                "tool_id": tool_id,
                "category": category
            })
            
            # Create entity dependencies based on tool name
            entity_deps = self._identify_entity_dependencies(tool_name)
            
            for entity_name, is_required in entity_deps:
                dep_query = """
                MATCH (t:ToolNode {id: $tool_id})
                MATCH (e:EntityType {name: $entity_name})
                CREATE (t)-[:REQUIRES_ENTITY {is_required: $is_required}]->(e)
                """
                
                self.db.execute_query(dep_query, {
                    "tool_id": tool_id,
                    "entity_name": entity_name,
                    "is_required": is_required
                })
            
        except Exception as e:
            logger.error(f"Failed to create relationships for {tool_name}: {e}")
    
    def _identify_entity_dependencies(self, tool_name: str) -> List[tuple]:
        """Identify what entities a tool depends on"""
        dependencies = []
        
        # Tools that add tasks to projects require projects
        if "add_task_to_project" in tool_name:
            dependencies.append(("Project", True))
        
        # Tools that assign tasks require users
        if "assign" in tool_name and "task" in tool_name:
            dependencies.append(("TaskTemplate", True))
            dependencies.append(("UserProfile", True))
        
        # Tools that update projects require projects
        if "update" in tool_name and "project" in tool_name:
            dependencies.append(("Project", True))
        
        return dependencies
    
    def create_static_tools(self):
        """Create static system tools in the graph"""
        static_tools = [
            {
                "id": "create_project",
                "name": "create_project",
                "description": "Create a new renewable energy project",
                "tool_type": "create",
                "category": "project_management",
                "complexity": "simple",
                "parameters": json.dumps({"name": "string", "description": "string", "owner": "string"}),
                "cypher_template": "CREATE (p:Project {id: randomUUID(), name: $name, description: $description, owner: $owner, embedding: $embedding, created_at: datetime()}) RETURN p.id as project_id, p.name as name",
                "created_by": "system"
            },
            {
                "id": "list_projects",
                "name": "list_projects", 
                "description": "List all projects in the system",
                "tool_type": "read",
                "category": "project_management",
                "complexity": "simple",
                "parameters": json.dumps({}),
                "cypher_template": "MATCH (p:Project) RETURN p.id as id, p.name as name, p.description as description, p.owner as owner ORDER BY p.created_at DESC",
                "created_by": "system"
            },
            {
                "id": "semantic_search",
                "name": "semantic_search",
                "description": "Search for projects, processes, and tasks using semantic similarity",
                "tool_type": "search",
                "category": "search_analytics", 
                "complexity": "moderate",
                "parameters": json.dumps({"query": "string", "labels": "array", "limit": "integer"}),
                "cypher_template": "CALL db.index.vector.queryNodes($index_name, $limit, $query_embedding) YIELD node, score RETURN node, score",
                "created_by": "system"
            }
        ]
        
        for tool in static_tools:
            try:
                # Create ToolNode
                query = """
                CREATE (t:ToolNode {
                    id: $id,
                    name: $name,
                    description: $description,
                    tool_type: $tool_type,
                    category: $category,
                    complexity: $complexity,
                    parameters: $parameters,
                    cypher_template: $cypher_template,
                    python_code: null,
                    created_by: $created_by,
                    created_at: datetime(),
                    updated_at: datetime(),
                    status: 'active',
                    usage_count: 0,
                    success_rate: 1.0,
                    tags: [],
                    embedding: null
                })
                """
                
                self.db.execute_query(query, tool)
                
                # Create capabilities and relationships
                self._create_tool_capabilities(tool['id'], tool['name'], tool['tool_type'])
                self._create_tool_relationships(tool['id'], tool['name'], tool['category'])
                
                logger.info(f"✓ Created static tool: {tool['name']}")
                
            except Exception as e:
                logger.error(f"✗ Failed to create static tool {tool['name']}: {e}")
    
    def setup_all(self):
        """Run complete tool graph setup"""
        logger.info("🚀 Starting tool graph setup...")
        
        logger.info("📋 Creating tool graph schema...")
        self.setup_tool_graph_schema()
        
        logger.info("📂 Creating base categories...")
        self.create_base_categories()
        
        logger.info("🏗️ Creating base entity types...")
        self.create_base_entity_types()
        
        logger.info("🔧 Creating static tools...")
        self.create_static_tools()
        
        logger.info("🔄 Migrating dynamic tools...")
        self.migrate_dynamic_tools_to_graph()
        
        logger.info("✅ Tool graph setup complete!")

def main():
    """Main setup function"""
    setup = ToolGraphSetup()
    setup.setup_all()

if __name__ == "__main__":
    main()