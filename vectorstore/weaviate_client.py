"""
Weaviate vector database client with schema management.
Uses v3 client for Python 3.13 compatibility.
"""

import weaviate
from typing import List, Optional, Dict, Any

from langchain.schema import Document
from config.settings import settings


class WeaviateManager:
    def __init__(self):
        self.client = None
        self.collection_name = settings.WEAVIATE_COLLECTION_NAME
        self.class_name = "CodeChunk"  # v3 uses "class" not "collection"
        self._connect()
        self._ensure_schema()
    
    def _connect(self):
        """Connect to Weaviate v3."""
        try:
            self.client = weaviate.Client(
                url=settings.WEAVIATE_URL,
            )
            
            # Test connection
            if not self.client.is_ready():
                raise ConnectionError("Weaviate not ready")
                
            print("✅ Connected to Weaviate v3")
                
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Weaviate: {e}")
    
    def _ensure_schema(self):
        """Create schema if not exists (v3 syntax)."""
        
        # Check if class exists
        schema = self.client.schema.get()
        existing_classes = [cls["class"] for cls in schema.get("classes", [])]
        
        if self.class_name in existing_classes:
            return
        
        # Define class schema
        class_obj = {
            "class": self.class_name,
            "vectorizer": "none",  # We provide our own vectors
            "properties": [
                {"name": "content", "dataType": ["text"]},
                {"name": "file_path", "dataType": ["text"]},
                {"name": "filename", "dataType": ["text"]},
                {"name": "extension", "dataType": ["text"]},
                {"name": "repo_name", "dataType": ["text"]},
                {"name": "line_start", "dataType": ["int"]},
                {"name": "line_end", "dataType": ["int"]},
                {"name": "entity_type", "dataType": ["text"]},
                {"name": "entity_name", "dataType": ["text"]},
                {"name": "chunk_id", "dataType": ["text"]},
            ],
            "vectorIndexConfig": {
                "distance": "cosine",
                "efConstruction": settings.HNSW_EF_CONSTRUCTION,
                "ef": settings.HNSW_EF,
                "maxConnections": settings.HNSW_MAX_CONNECTIONS,
            }
        }
        
        self.client.schema.create_class(class_obj)
        print(f"✅ Created schema: {self.class_name}")
    
    def upsert_documents(self, documents: List[Document], batch_size: int = 100):
        """Insert documents with embeddings using v3 batch API."""
        
        with self.client.batch as batch:
            batch.batch_size = batch_size
            
            for doc in documents:
                properties = {
                    "content": doc.page_content,
                    "file_path": doc.metadata.get("file_path", ""),
                    "filename": doc.metadata.get("filename", ""),
                    "extension": doc.metadata.get("extension", ""),
                    "repo_name": doc.metadata.get("repo_name", ""),
                    "line_start": doc.metadata.get("line_start", 0),
                    "line_end": doc.metadata.get("line_end", 0),
                    "entity_type": doc.metadata.get("entity_type", ""),
                    "entity_name": doc.metadata.get("entity_name", ""),
                    "chunk_id": doc.metadata.get("chunk_id", ""),
                }
                
                vector = doc.metadata.get("embedding")
                
                batch.add_data_object(
                    data_object=properties,
                    class_name=self.class_name,
                    vector=vector
                )
    
    def hybrid_search(
        self,
        query: str,
        query_vector: List[float],
        limit: int = 5,
        alpha: float = 0.75,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Document]:
        """Hybrid search using v3 query API."""
        
        # Build where filter if provided
        where_filter = None
        if filters:
            operands = []
            for key, value in filters.items():
                operands.append({
                    "path": [key],
                    "operator": "Equal",
                    "valueText": value
                })
            
            if len(operands) == 1:
                where_filter = operands[0]
            elif len(operands) > 1:
                where_filter = {
                    "operator": "And",
                    "operands": operands
                }
        
        # Execute hybrid query
        result = (
            self.client.query
            .get(self.class_name, [
                "content", "file_path", "filename", "extension",
                "repo_name", "line_start", "line_end",
                "entity_type", "entity_name", "chunk_id"
            ])
            .with_hybrid(query=query, vector=query_vector, alpha=alpha)
            .with_limit(limit)
            .with_additional(["score"])
        )
        
        if where_filter:
            result = result.with_where(where_filter)
        
        response = result.do()
        
        # Parse response
        documents = []
        items = response.get("data", {}).get("Get", {}).get(self.class_name, [])
        
        for item in items:
            # FIX: Convert score to float
            score_value = item.get("_additional", {}).get("score", 0)
            try:
                score_float = float(score_value)
            except (ValueError, TypeError):
                score_float = 0.0
            
            metadata = {
                "file_path": item.get("file_path"),
                "filename": item.get("filename"),
                "extension": item.get("extension"),
                "repo_name": item.get("repo_name"),
                "line_start": item.get("line_start"),
                "line_end": item.get("line_end"),
                "entity_type": item.get("entity_type"),
                "entity_name": item.get("entity_name"),
                "chunk_id": item.get("chunk_id"),
                "score": score_float  # Now it's a float
            }
            
            doc = Document(
                page_content=item.get("content", ""),
                metadata=metadata
            )
            documents.append(doc)
        
        return documents
    
    def delete_by_repo(self, repo_name: str):
        """Delete all documents from a specific repository."""
        where_filter = {
            "path": ["repo_name"],
            "operator": "Equal",
            "valueText": repo_name
        }
        
        self.client.batch.delete_objects(
            class_name=self.class_name,
            where=where_filter
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get collection statistics."""
        result = (
            self.client.query
            .aggregate(self.class_name)
            .with_meta_count()
            .do()
        )
        
        count = result.get("data", {}).get("Aggregate", {}).get(self.class_name, [{}])[0].get("meta", {}).get("count", 0)
        
        return {
            "total_objects": count,
            "collection_name": self.class_name
        }
    
    def close(self):
        """Close connection (v3 doesn't need explicit close, but for consistency)."""
        pass


weaviate_manager = WeaviateManager()