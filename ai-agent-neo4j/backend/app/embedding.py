"""
Embedding Pipeline for AI Agent
Handles text embedding generation using Ollama (local) or Gemini (remote).
"""

import os
import ollama
from typing import List, Optional
import logging
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()

logger = logging.getLogger(__name__)

class EmbeddingService:
    def __init__(self):
        self.ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.embedding_model = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        
        # Configure Gemini if API key is available
        if self.gemini_api_key and self.gemini_api_key != "your_gemini_api_key_here":
            genai.configure(api_key=self.gemini_api_key)
            self.use_gemini = True
            logger.info("Using Gemini for embeddings")
        else:
            self.use_gemini = False
            logger.info("Using Ollama for embeddings")
        
        # Test connection
        self._test_connection()
    
    def _test_connection(self):
        """Test the embedding service connection"""
        try:
            if self.use_gemini:
                # Test Gemini embedding
                result = genai.embed_content(
                    model="models/text-embedding-004",
                    content="test",
                    task_type="semantic_similarity"
                )
                logger.info("Gemini embedding service connected")
            else:
                # Test Ollama embedding
                response = ollama.embeddings(
                    model=self.embedding_model,
                    prompt="test"
                )
                logger.info("Ollama embedding service connected")
        except Exception as e:
            logger.warning(f"Embedding service test failed: {e}")
    
    def generate_embedding(self, text: str) -> Optional[List[float]]:
        """Generate embedding for a given text"""
        try:
            if self.use_gemini:
                return self._generate_gemini_embedding(text)
            else:
                return self._generate_ollama_embedding(text)
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            return None
    
    def _generate_gemini_embedding(self, text: str) -> List[float]:
        """Generate embedding using Gemini"""
        try:
            result = genai.embed_content(
                model="models/text-embedding-004",
                content=text,
                task_type="semantic_similarity"
            )
            return result['embedding']
        except Exception as e:
            logger.error(f"Gemini embedding failed: {e}")
            raise
    
    def _generate_ollama_embedding(self, text: str) -> List[float]:
        """Generate embedding using Ollama"""
        try:
            response = ollama.embeddings(
                model=self.embedding_model,
                prompt=text
            )
            return response['embedding']
        except Exception as e:
            logger.error(f"Ollama embedding failed: {e}")
            raise
    
    def generate_batch_embeddings(self, texts: List[str]) -> List[Optional[List[float]]]:
        """Generate embeddings for a batch of texts"""
        embeddings = []
        for text in texts:
            embedding = self.generate_embedding(text)
            embeddings.append(embedding)
        return embeddings
    
    def embed_entity_text(self, name: str, description: str) -> Optional[List[float]]:
        """Generate embedding for entity combining name and description"""
        combined_text = f"{name}. {description}"
        return self.generate_embedding(combined_text)

# Global embedding service instance
embedding_service: Optional[EmbeddingService] = None

def get_embedding_service() -> EmbeddingService:
    """Get or create embedding service singleton"""
    global embedding_service
    if embedding_service is None:
        embedding_service = EmbeddingService()
    return embedding_service