"""
Tool Templates for Dynamic Tool Generation
Reusable patterns for common tool operations.
"""

from typing import Dict, Any, List
from models.dynamic_tools import ToolType

class ToolTemplates:
    """Templates for generating common tool patterns"""
    
    TEMPLATES = {
        "add_entity_to_parent": {
            "description": "Add a new entity to a parent entity",
            "tool_type": ToolType.CREATE,
            "cypher_template": """
            MATCH (parent:{parent_type} {{id: $parent_id}})
            CREATE (entity:{entity_type} {{
                id: $entity_id,
                name: $name,
                description: $description,
                created_at: datetime(),
                embedding: $embedding
            }})
            CREATE (parent)-[:{relationship}]->(entity)
            RETURN entity.id as id, entity.name as name, entity.description as description
            """,
            "parameters": {
                "parent_id": "string",
                "name": "string", 
                "description": "string"
            },
            "required_variables": ["parent_type", "entity_type", "relationship"]
        },
        
        "list_entities_by_parent": {
            "description": "List all entities belonging to a parent",
            "tool_type": ToolType.READ,
            "cypher_template": """
            MATCH (parent:{parent_type} {{id: $parent_id}})-[:{relationship}]->(entities:{entity_type})
            RETURN entities.id as id, entities.name as name, entities.description as description,
                   entities.created_at as created_at
            ORDER BY entities.created_at DESC
            """,
            "parameters": {
                "parent_id": "string"
            },
            "required_variables": ["parent_type", "entity_type", "relationship"]
        },
        
        "update_entity_property": {
            "description": "Update a property of an entity",
            "tool_type": ToolType.UPDATE,
            "cypher_template": """
            MATCH (entity:{entity_type} {{id: $entity_id}})
            SET entity.{property_name} = $new_value,
                entity.updated_at = datetime()
            RETURN entity.id as id, entity.{property_name} as updated_property
            """,
            "parameters": {
                "entity_id": "string",
                "new_value": "any"
            },
            "required_variables": ["entity_type", "property_name"]
        },
        
        "delete_entity": {
            "description": "Delete an entity and its relationships", 
            "tool_type": ToolType.DELETE,
            "cypher_template": """
            MATCH (entity:{entity_type} {{id: $entity_id}})
            DETACH DELETE entity
            RETURN "Deleted" as status
            """,
            "parameters": {
                "entity_id": "string"
            },
            "required_variables": ["entity_type"]
        },
        
        "search_entities_by_property": {
            "description": "Search entities by a specific property value",
            "tool_type": ToolType.SEARCH,
            "cypher_template": """
            MATCH (entity:{entity_type})
            WHERE entity.{property_name} CONTAINS $search_value
            RETURN entity.id as id, entity.name as name, entity.description as description,
                   entity.{property_name} as matched_property
            LIMIT $limit
            """,
            "parameters": {
                "search_value": "string",
                "limit": "integer"
            },
            "required_variables": ["entity_type", "property_name"]
        },
        
        "connect_entities": {
            "description": "Create a relationship between two entities",
            "tool_type": ToolType.CREATE,
            "cypher_template": """
            MATCH (from:{from_type} {{id: $from_id}})
            MATCH (to:{to_type} {{id: $to_id}})
            CREATE (from)-[r:{relationship} {{created_at: datetime()}}]->(to)
            RETURN type(r) as relationship_created
            """,
            "parameters": {
                "from_id": "string",
                "to_id": "string"
            },
            "required_variables": ["from_type", "to_type", "relationship"]
        }
    }
    
    # Domain-specific templates for your project management system
    PROJECT_TEMPLATES = {
        "add_task_to_project": {
            "parent_type": "Project",
            "entity_type": "TaskTemplate", 
            "relationship": "HAS_TASK",
            "base_template": "add_entity_to_parent"
        },
        
        "list_project_tasks": {
            "parent_type": "Project",
            "entity_type": "TaskTemplate",
            "relationship": "HAS_TASK", 
            "base_template": "list_entities_by_parent"
        },
        
        "add_process_to_project": {
            "parent_type": "Project",
            "entity_type": "ProcessInstance",
            "relationship": "USES_PROCESS_VERSION",
            "base_template": "add_entity_to_parent"
        },
        
        "assign_task_to_user": {
            "from_type": "TaskTemplate",
            "to_type": "UserProfile", 
            "relationship": "ASSIGNED_TO",
            "base_template": "connect_entities"
        },
        
        "update_project_status": {
            "entity_type": "Project",
            "property_name": "status",
            "base_template": "update_entity_property"
        },
        
        "search_projects_by_owner": {
            "entity_type": "Project",
            "property_name": "owner",
            "base_template": "search_entities_by_property"
        }
    }
    
    @classmethod
    def get_template(cls, template_name: str) -> Dict[str, Any]:
        """Get a base template by name"""
        return cls.TEMPLATES.get(template_name, {})
    
    @classmethod
    def get_project_template(cls, template_name: str) -> Dict[str, Any]:
        """Get a project-specific template"""
        project_template = cls.PROJECT_TEMPLATES.get(template_name, {})
        if not project_template:
            return {}
            
        base_template_name = project_template.get("base_template")
        base_template = cls.get_template(base_template_name)
        
        if not base_template:
            return {}
            
        # Merge project-specific variables with base template
        result = base_template.copy()
        result["variables"] = {k: v for k, v in project_template.items() if k != "base_template"}
        
        return result
    
    @classmethod
    def generate_cypher_from_template(cls, template_name: str, variables: Dict[str, str]) -> str:
        """Generate actual Cypher query from template and variables"""
        template = cls.get_template(template_name)
        if not template:
            return ""
            
        cypher = template["cypher_template"]
        
        # Replace template variables
        for var_name, var_value in variables.items():
            cypher = cypher.replace(f"{{{var_name}}}", var_value)
            
        return cypher.strip()
    
    @classmethod
    def list_templates(cls) -> List[str]:
        """List all available template names"""
        return list(cls.TEMPLATES.keys()) + list(cls.PROJECT_TEMPLATES.keys())
    
    @classmethod
    def find_matching_templates(cls, functionality_description: str) -> List[str]:
        """Find templates that might match the requested functionality"""
        description_lower = functionality_description.lower()
        matches = []
        
        # Check base templates
        for name, template in cls.TEMPLATES.items():
            if any(keyword in description_lower for keyword in template["description"].lower().split()):
                matches.append(name)
        
        # Check project templates  
        for name, _ in cls.PROJECT_TEMPLATES.items():
            if any(keyword in description_lower for keyword in name.split("_")):
                matches.append(name)
                
        return matches