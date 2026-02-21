"""
Retrieval layer with hybrid search and reranking.
"""

from typing import List, Optional, Dict, Any

from langchain.schema import Document

from config.settings import settings
from embeddings.embedding_provider import embedding_provider
from vectorstore.weaviate_client import weaviate_manager


class CodeRetriever:
    def __init__(self):
        self.embedding_provider = embedding_provider
        self.vectorstore = weaviate_manager
    
    def hybrid_retrieve(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = None,
        alpha: float = None
    ) -> List[Document]:
        top_k = top_k or settings.TOP_K_RETRIEVAL
        alpha = alpha or settings.HYBRID_ALPHA
        
        query_vector = self.embedding_provider.embed_query(query)
        
        results = self.vectorstore.hybrid_search(
            query=query,
            query_vector=query_vector,
            limit=top_k,
            alpha=alpha,
            filters=filters
        )
        
        # FIX: Ensure threshold is float and handle string scores
        threshold = float(settings.SIMILARITY_THRESHOLD)
        filtered_results = []
        
        for doc in results:
            score = doc.metadata.get("score", 0)
            # Convert to float if it's a string
            if isinstance(score, str):
                try:
                    score = float(score)
                except ValueError:
                    score = 0.0
            doc.metadata["score"] = score  # Update with float value
            
            if score >= threshold:
                filtered_results.append(doc)
        
        return filtered_results or results
    
    def filtered_retrieve(
        self,
        query: str,
        file_extension: Optional[str] = None,
        repo_name: Optional[str] = None,
        top_k: int = None
    ) -> List[Document]:
        filters = {}
        if file_extension:
            filters["extension"] = file_extension
        if repo_name:
            filters["repo_name"] = repo_name
        
        return self.hybrid_retrieve(query, filters=filters, top_k=top_k)