"""
Embedding generation with BGE model.
Why: Consistent embedding generation is critical for retrieval accuracy.
"""

import torch
import numpy as np
from typing import List, Union
from langchain.schema import Document
from langchain_huggingface import HuggingFaceEmbeddings

from config.settings import settings


class EmbeddingProvider:
    """
    Manages BGE embeddings with batching and normalization.
    Singleton pattern ensures model loaded once.
    """
    
    _instance = None
    
    def __new__(cls):
        """Singleton to prevent loading model multiple times."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self.model_name = settings.EMBEDDING_MODEL
        self.device = settings.EMBEDDING_DEVICE
        
        # Initialize HuggingFace embeddings via LangChain
        # BGE models benefit from specific prompt templates
        self.embeddings = HuggingFaceEmbeddings(
            model_name=self.model_name,
            model_kwargs={
                "device": self.device,
                "trust_remote_code": True
            },
            encode_kwargs={
                "normalize_embeddings": True,  # Critical for cosine similarity
                "batch_size": settings.EMBEDDING_BATCH_SIZE
            }
        )
        
        # BGE specific: Add prompt for retrieval tasks
        self.query_prompt = "Represent this sentence for searching relevant passages: "
        
        self._initialized = True
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Embed documents (code chunks).
        Documents don't need the query prefix.
        """
        return self.embeddings.embed_documents(texts)
    
    def embed_query(self, text: str) -> List[float]:
        """
        Embed query with BGE-specific prompt.
        Why prompt: BGE models trained with specific prefixes for asymmetric retrieval.
        """
        # BGE models perform better with query prefix for retrieval
        prompted_text = self.query_prompt + text
        return self.embeddings.embed_query(prompted_text)
    
    def embed_documents_batch(self, documents: List[Document]) -> List[Document]:
        """
        Embed documents in batches and attach vectors to metadata.
        Returns documents with 'embedding' field populated.
        """
        texts = [doc.page_content for doc in documents]
        
        # Generate embeddings in batches
        embeddings = self.embed_documents(texts)
        
        # Attach to documents
        for doc, embedding in zip(documents, embeddings):
            doc.metadata["embedding"] = embedding
        
        return documents
    
    def compute_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Compute cosine similarity between two vectors.
        """
        v1 = np.array(vec1)
        v2 = np.array(vec2)
        
        # Vectors are normalized, so dot product = cosine similarity
        return float(np.dot(v1, v2))
    
    @property
    def dimension(self) -> int:
        """Return embedding dimension."""
        return settings.VECTOR_DIMENSION


# Global instance
embedding_provider = EmbeddingProvider()