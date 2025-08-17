"""
Neo4j Database Connection Management
Handles connection pooling and session management for the AI agent.
"""

from neo4j import GraphDatabase, Session
import os
from dotenv import load_dotenv
from typing import Optional, Dict, Any, List
import logging

load_dotenv()

logger = logging.getLogger(__name__)

class Neo4jConnection:
    def __init__(self):
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = os.getenv("NEO4J_USER", "neo4j")
        self.password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = None
        self._connect()
    
    def _connect(self):
        """Establish connection to Neo4j"""
        try:
            self.driver = GraphDatabase.driver(
                self.uri, 
                auth=(self.user, self.password),
                max_connection_lifetime=3600,
                max_connection_pool_size=50,
                connection_acquisition_timeout=60
            )
            # Test connection
            with self.driver.session() as session:
                session.run("RETURN 1")
            logger.info("Connected to Neo4j successfully")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise
    
    def close(self):
        """Close the driver connection"""
        if self.driver:
            self.driver.close()
            logger.info("Neo4j connection closed")
    
    def execute_query(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Execute a read query and return results"""
        try:
            with self.driver.session() as session:
                result = session.run(query, parameters or {})
                return [record.data() for record in result]
        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise
    
    def execute_write(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute a write query and return result summary"""
        try:
            with self.driver.session() as session:
                result = session.run(query, parameters or {})
                summary = result.consume()
                return {
                    "nodes_created": summary.counters.nodes_created,
                    "relationships_created": summary.counters.relationships_created,
                    "properties_set": summary.counters.properties_set
                }
        except Exception as e:
            logger.error(f"Write query execution failed: {e}")
            raise
    
    def execute_transaction(self, transaction_func, *args, **kwargs):
        """Execute a transaction function"""
        try:
            with self.driver.session() as session:
                return session.execute_write(transaction_func, *args, **kwargs)
        except Exception as e:
            logger.error(f"Transaction execution failed: {e}")
            raise

# Global connection instance
neo4j_connection: Optional[Neo4jConnection] = None

def get_neo4j_connection() -> Neo4jConnection:
    """Get or create Neo4j connection singleton"""
    global neo4j_connection
    if neo4j_connection is None:
        neo4j_connection = Neo4jConnection()
    return neo4j_connection

def close_neo4j_connection():
    """Close the global Neo4j connection"""
    global neo4j_connection
    if neo4j_connection:
        neo4j_connection.close()
        neo4j_connection = None