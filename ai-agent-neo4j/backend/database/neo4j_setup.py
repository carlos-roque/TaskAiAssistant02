"""
Neo4j Database Setup with Vector Indexes
Creates constraints, indexes, and vector indexes for the AI agent domain model.
"""

from neo4j import GraphDatabase
import os
from dotenv import load_dotenv

load_dotenv()

class Neo4jSetup:
    def __init__(self):
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = os.getenv("NEO4J_USER", "neo4j")
        self.password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = None
    
    def connect(self):
        """Connect to Neo4j database"""
        try:
            self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
            # Test connection
            with self.driver.session() as session:
                result = session.run("RETURN 'Connected successfully' as message")
                print(result.single()["message"])
            return True
        except Exception as e:
            print(f"Failed to connect to Neo4j: {e}")
            return False
    
    def close(self):
        """Close database connection"""
        if self.driver:
            self.driver.close()
    
    def setup_constraints(self):
        """Create unique constraints for domain entities"""
        constraints = [
            "CREATE CONSTRAINT project_id_unique IF NOT EXISTS FOR (p:Project) REQUIRE p.id IS UNIQUE",
            "CREATE CONSTRAINT process_template_id_unique IF NOT EXISTS FOR (pt:ProcessTemplate) REQUIRE pt.id IS UNIQUE",
            "CREATE CONSTRAINT process_version_id_unique IF NOT EXISTS FOR (pv:ProcessVersion) REQUIRE pv.id IS UNIQUE",
            "CREATE CONSTRAINT process_instance_id_unique IF NOT EXISTS FOR (pi:ProcessInstance) REQUIRE pi.id IS UNIQUE",
            "CREATE CONSTRAINT task_template_id_unique IF NOT EXISTS FOR (tt:TaskTemplate) REQUIRE tt.id IS UNIQUE",
            "CREATE CONSTRAINT task_instance_id_unique IF NOT EXISTS FOR (ti:TaskInstance) REQUIRE ti.id IS UNIQUE",
            # Dynamic tool constraints
            "CREATE CONSTRAINT dynamic_tool_id_unique IF NOT EXISTS FOR (dt:DynamicTool) REQUIRE dt.id IS UNIQUE",
            "CREATE CONSTRAINT user_profile_user_id_unique IF NOT EXISTS FOR (up:UserProfile) REQUIRE up.user_id IS UNIQUE",
            "CREATE CONSTRAINT user_feedback_id_unique IF NOT EXISTS FOR (uf:UserFeedback) REQUIRE uf.id IS UNIQUE",
            "CREATE CONSTRAINT learning_pattern_id_unique IF NOT EXISTS FOR (lp:LearningPattern) REQUIRE lp.id IS UNIQUE"
        ]
        
        with self.driver.session() as session:
            for constraint in constraints:
                try:
                    session.run(constraint)
                    print(f"✓ Created constraint: {constraint.split('(')[1].split(')')[0]}")
                except Exception as e:
                    print(f"✗ Failed to create constraint: {e}")
    
    def setup_vector_indexes(self):
        """Create vector indexes for embeddings"""
        # Embedding dimension for nomic-embed-text is 768
        vector_indexes = [
            {
                "name": "project_embeddings",
                "query": "CREATE VECTOR INDEX project_embeddings IF NOT EXISTS FOR (p:Project) ON p.embedding OPTIONS {indexConfig: {`vector.dimensions`: 768, `vector.similarity_function`: 'cosine'}}"
            },
            {
                "name": "process_template_embeddings", 
                "query": "CREATE VECTOR INDEX process_template_embeddings IF NOT EXISTS FOR (pt:ProcessTemplate) ON pt.embedding OPTIONS {indexConfig: {`vector.dimensions`: 768, `vector.similarity_function`: 'cosine'}}"
            },
            {
                "name": "process_version_embeddings",
                "query": "CREATE VECTOR INDEX process_version_embeddings IF NOT EXISTS FOR (pv:ProcessVersion) ON pv.embedding OPTIONS {indexConfig: {`vector.dimensions`: 768, `vector.similarity_function`: 'cosine'}}"
            },
            {
                "name": "task_template_embeddings",
                "query": "CREATE VECTOR INDEX task_template_embeddings IF NOT EXISTS FOR (tt:TaskTemplate) ON tt.embedding OPTIONS {indexConfig: {`vector.dimensions`: 768, `vector.similarity_function`: 'cosine'}}"
            },
            # Dynamic tool vector indexes
            {
                "name": "user_feedback_embeddings",
                "query": "CREATE VECTOR INDEX user_feedback_embeddings IF NOT EXISTS FOR (uf:UserFeedback) ON uf.embedding OPTIONS {indexConfig: {`vector.dimensions`: 768, `vector.similarity_function`: 'cosine'}}"
            }
        ]
        
        with self.driver.session() as session:
            for index in vector_indexes:
                try:
                    session.run(index["query"])
                    print(f"✓ Created vector index: {index['name']}")
                except Exception as e:
                    print(f"✗ Failed to create vector index {index['name']}: {e}")
    
    def setup_regular_indexes(self):
        """Create regular indexes for common queries"""
        indexes = [
            "CREATE INDEX project_name_index IF NOT EXISTS FOR (p:Project) ON p.name",
            "CREATE INDEX project_owner_index IF NOT EXISTS FOR (p:Project) ON p.owner",
            "CREATE INDEX process_template_name_index IF NOT EXISTS FOR (pt:ProcessTemplate) ON pt.name",
            "CREATE INDEX process_version_latest_index IF NOT EXISTS FOR (pv:ProcessVersion) ON pv.is_latest",
            "CREATE INDEX task_template_name_index IF NOT EXISTS FOR (tt:TaskTemplate) ON tt.name",
            "CREATE INDEX process_instance_status_index IF NOT EXISTS FOR (pi:ProcessInstance) ON pi.status",
            "CREATE INDEX task_instance_status_index IF NOT EXISTS FOR (ti:TaskInstance) ON ti.status",
            # Dynamic tool indexes
            "CREATE INDEX dynamic_tool_name_index IF NOT EXISTS FOR (dt:DynamicTool) ON dt.name",
            "CREATE INDEX dynamic_tool_type_index IF NOT EXISTS FOR (dt:DynamicTool) ON dt.tool_type",
            "CREATE INDEX dynamic_tool_status_index IF NOT EXISTS FOR (dt:DynamicTool) ON dt.status",
            "CREATE INDEX dynamic_tool_created_by_index IF NOT EXISTS FOR (dt:DynamicTool) ON dt.created_by",
            "CREATE INDEX user_feedback_type_index IF NOT EXISTS FOR (uf:UserFeedback) ON uf.feedback_type",
            "CREATE INDEX learning_pattern_type_index IF NOT EXISTS FOR (lp:LearningPattern) ON lp.pattern_type"
        ]
        
        with self.driver.session() as session:
            for index in indexes:
                try:
                    session.run(index)
                    print(f"✓ Created index: {index.split('ON')[1].strip()}")
                except Exception as e:
                    print(f"✗ Failed to create index: {e}")
    
    def create_sample_data(self):
        """Create some sample data for testing"""
        sample_queries = [
            """
            CREATE (p:Project {
                id: 'solar-farm-ny',
                name: 'Solar Farm NY',
                description: 'Large-scale solar photovoltaic installation in upstate New York',
                owner: 'renewable-energy-corp',
                created_at: datetime(),
                embedding: null
            })
            """,
            """
            CREATE (pt:ProcessTemplate {
                id: 'interconnection-process',
                name: 'Grid Interconnection Process',
                description: 'Standard process for connecting renewable energy projects to the electrical grid',
                owner: 'grid-operations',
                embedding: null
            })
            """,
            """
            CREATE (tt1:TaskTemplate {
                id: 'submit-application',
                name: 'Submit Interconnection Application',
                description: 'Complete and submit the formal application for grid interconnection',
                acceptance: 'Application submitted and acknowledged by utility company',
                embedding: null
            })
            """,
            """
            CREATE (tt2:TaskTemplate {
                id: 'technical-review',
                name: 'Technical System Review',
                description: 'Conduct technical analysis of the proposed interconnection',
                acceptance: 'Technical review completed and approved by engineering team',
                embedding: null
            })
            """
        ]
        
        with self.driver.session() as session:
            for query in sample_queries:
                try:
                    session.run(query)
                    print("✓ Created sample data")
                except Exception as e:
                    print(f"✗ Failed to create sample data: {e}")
    
    def setup_all(self):
        """Run complete database setup"""
        print("🚀 Starting Neo4j database setup...")
        
        if not self.connect():
            return False
            
        print("\n📋 Creating constraints...")
        self.setup_constraints()
        
        print("\n🔍 Creating regular indexes...")
        self.setup_regular_indexes()
        
        print("\n🎯 Creating vector indexes...")
        self.setup_vector_indexes()
        
        print("\n📊 Creating sample data...")
        self.create_sample_data()
        
        print("\n✅ Database setup complete!")
        return True

def main():
    """Main setup function"""
    setup = Neo4jSetup()
    try:
        setup.setup_all()
    finally:
        setup.close()

if __name__ == "__main__":
    main()