"""
Pydantic models for API request/response validation.
Why: Separate schema definitions from business logic for maintainability.
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, HttpUrl, validator

from config.settings import settings


# ============== Request Models ==============

class IngestRequest(BaseModel):
    """Request to ingest a GitHub repository."""
    repo_url: HttpUrl = Field(
        ..., 
        description="GitHub repository URL (https://github.com/owner/repo)",
        example="https://github.com/tiangolo/fastapi"
    )
    
    @validator('repo_url')
    def validate_github_domain(cls, v):
        """Ensure URL is from github.com."""
        if 'github.com' not in str(v):
            raise ValueError('Only GitHub URLs are supported')
        return v


class QueryRequest(BaseModel):
    """Request to query the codebase."""
    question: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Natural language question about the code",
        example="How is authentication implemented?"
    )
    repo_filter: Optional[str] = Field(
        None,
        description="Filter results to specific repository name",
        example="fastapi"
    )
    file_extension: Optional[str] = Field(
        None,
        description="Filter by file extension (e.g., .py, .js)",
        example=".py"
    )
    top_k: Optional[int] = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of source chunks to retrieve"
    )
    hybrid_alpha: Optional[float] = Field(
        default=0.75,
        ge=0.0,
        le=1.0,
        description="Hybrid search weight: 0=keyword only, 1=vector only"
    )
    
    @validator('file_extension')
    def validate_extension(cls, v):
        """Ensure extension starts with dot."""
        if v and not v.startswith('.'):
            return f".{v}"
        return v


class DeleteRequest(BaseModel):
    """Request to delete a repository from index."""
    repo_name: str = Field(
        ...,
        description="Name of repository to delete",
        example="fastapi"
    )
    confirm: bool = Field(
        False,
        description="Must be True to confirm deletion"
    )


# ============== Response Models ==============

class IngestStatus(BaseModel):
    """Status of ingestion job."""
    job_id: str = Field(..., description="Unique job identifier")
    status: str = Field(..., description="pending|processing|completed|failed")
    message: str = Field(..., description="Human-readable status")
    progress_percent: Optional[int] = Field(None, description="Ingestion progress 0-100")
    repo_name: Optional[str] = None
    files_processed: Optional[int] = None
    chunks_indexed: Optional[int] = None
    error: Optional[str] = None


class SourceReference(BaseModel):
    """Individual source code reference."""
    file_path: str = Field(..., description="Relative path to file")
    line_numbers: str = Field(..., description="Line range (e.g., 15-42)")
    snippet: str = Field(..., description="Relevant code snippet")
    score: float = Field(..., description="Relevance score 0-1")
    entity_type: Optional[str] = Field(None, description="function|class|module")
    entity_name: Optional[str] = Field(None, description="Name of function/class")


class QueryResponse(BaseModel):
    """Response to code query."""
    answer: str = Field(..., description="Generated answer with citations")
    sources: List[SourceReference] = Field(..., description="Source code references")
    query_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional query info (latency, model used, etc.)"
    )


class StatsResponse(BaseModel):
    """Vector store statistics."""
    total_objects: int
    collection_name: str
    indexed_repos: List[str] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Standard error response."""
    error: str
    detail: Optional[str] = None
    request_id: Optional[str] = None


# ============== WebSocket Models ==============

class StreamChunk(BaseModel):
    """Streaming response chunk."""
    type: str = Field(..., description="token|sources|done|error")
    content: Optional[str] = None
    sources: Optional[List[SourceReference]] = None
    error: Optional[str] = None


# ============== Internal Models ==============

class RepoInfo(BaseModel):
    """Repository metadata."""
    name: str
    url: str
    indexed_at: str
    file_count: int
    chunk_count: int
    size_mb: float