"""
FastAPI application - Working version
"""

import uuid
import time
import asyncio
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, BackgroundTasks, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, HttpUrl, Field, field_validator
from sqlalchemy.orm import Session
from jose import JWTError, jwt
import httpx

# Database
from database.database import init_db, get_db, get_db_session
from database import crud
from database.models import User

# Core
from config.settings import settings
from utils.security import SecurityValidator, RateLimiter
from ingestion.repo_loader import RepositoryLoader
from chunking.code_splitter import CodeSplitter
from embeddings.embedding_provider import embedding_provider
from vectorstore.weaviate_client import weaviate_manager

# Auth router
from api.auth import router as auth_router

rate_limiter = RateLimiter(max_requests=10, window_seconds=60)
security = HTTPBearer(auto_error=False)

ingestion_jobs: Dict[str, Dict[str, Any]] = {}


# ==================== MODELS ====================

class IngestRequest(BaseModel):
    repo_url: HttpUrl


class IngestResponse(BaseModel):
    job_id: str
    status: str
    message: str
    repo_name: Optional[str] = None


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=1000)
    repo_filter: Optional[str] = None
    file_extension: Optional[str] = None

    @field_validator("file_extension")
    @classmethod
    def validate_extension(cls, v):
        if v and not v.startswith("."):
            return f".{v}"
        return v


class Source(BaseModel):
    file_path: str
    line_numbers: str
    snippet: str
    score: float


class QueryResponse(BaseModel):
    answer: str
    sources: List[Source]


# ==================== LIFESPAN ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
        print("✅ Database initialized")
    except Exception as e:
        print(f"⚠️ Database init warning: {e}")

    try:
        if weaviate_manager.client.is_ready():
            print("✅ Weaviate connected")
    except Exception as e:
        print(f"⚠️ Weaviate warning: {e}")

    print("🚀 API starting...")
    yield

    try:
        weaviate_manager.close()
    except:
        pass


# ==================== APP ====================

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)


# ==================== AUTH ====================

async def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> Optional[User]:
    if not credentials:
        return None

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET_KEY,
            algorithms=["HS256"]
        )
        email = payload.get("sub")
        if email:
            return crud.get_user_by_email(db, email)
    except JWTError:
        return None
    return None


# ==================== REPOS ====================

@app.get("/repos")
async def list_repositories(
    user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    if not user:
        return {"repos": [], "total": 0}

    repos = crud.get_user_repositories(db, user.id)

    return {
        "repos": [
            {
                "name": r.name,
                "url": r.url,
                "status": r.status,
                "progress": r.progress,
                "files_count": r.files_count,
                "chunks_count": r.chunks_count,
                "created_at": r.created_at.isoformat() if r.created_at else "",
                "updated_at": r.updated_at.isoformat() if r.updated_at else "",
            }
            for r in repos
        ],
        "total": len(repos),
    }


@app.delete("/repos/{repo_name}")
async def delete_repository(
    repo_name: str,
    user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    repo = crud.get_repository_by_name(db, repo_name, owner_id=user.id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    try:
        weaviate_manager.delete_by_repo(repo_name)
    except Exception as e:
        print(f"Warning: Could not delete from Weaviate: {e}")

    crud.delete_repository(db, repo.id)

    return {"message": "Repository deleted successfully"}


# ==================== INGEST ====================

@app.post("/ingest", response_model=IngestResponse)
async def ingest_repository(
    request: IngestRequest,
    background_tasks: BackgroundTasks,
    req: Request,
    user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    is_valid, error = SecurityValidator.validate_github_url(str(request.repo_url))
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)

    job_id = str(uuid.uuid4())
    repo_name = str(request.repo_url).rstrip("/").split("/")[-1]

    existing = crud.get_repository_by_name(db, repo_name, owner_id=user.id)
    if existing:
        raise HTTPException(status_code=400, detail=f"Repository '{repo_name}' already exists")

    crud.create_repository(
        db,
        name=repo_name,
        url=str(request.repo_url),
        owner_id=user.id,
    )

    ingestion_jobs[job_id] = {
        "job_id": job_id,
        "status": "processing",
        "repo_name": repo_name,
        "created_at": datetime.utcnow().isoformat(),
    }

    background_tasks.add_task(process_ingestion, str(request.repo_url), job_id, user.id)

    return IngestResponse(
        job_id=job_id,
        status="processing",
        message="Repository ingestion started",
        repo_name=repo_name,
    )


async def process_ingestion(repo_url: str, job_id: str, user_id: str):
    loader = RepositoryLoader()
    splitter = CodeSplitter()
    db = get_db_session()

    try:
        documents, metadata = await loader.load_repository(repo_url)
        
        if not documents:
            repo_name = repo_url.rstrip("/").split("/")[-1]
            repo = crud.get_repository_by_name(db, repo_name, owner_id=user_id)
            if repo:
                crud.update_repository_status(db, repo.id, "error", error_message="No documents found")
            ingestion_jobs[job_id]["status"] = "failed"
            return

        chunks = splitter.split_documents(documents)
        chunks = splitter.merge_small_chunks(chunks)
        chunks = embedding_provider.embed_documents_batch(chunks)
        weaviate_manager.upsert_documents(chunks)
        loader.cleanup(metadata)

        repo_name = repo_url.rstrip("/").split("/")[-1]
        repo = crud.get_repository_by_name(db, repo_name, owner_id=user_id)
        if repo:
            crud.update_repository_status(
                db, 
                repo.id, 
                "ready", 
                progress=100,
                files_count=len(documents),
                chunks_count=len(chunks)
            )

        ingestion_jobs[job_id]["status"] = "completed"
        print(f"[{job_id}] ✅ Completed: {len(documents)} files → {len(chunks)} chunks")

    except Exception as e:
        print(f"[{job_id}] ❌ Error: {str(e)}")
        ingestion_jobs[job_id]["status"] = "failed"
        ingestion_jobs[job_id]["error"] = str(e)
        
        try:
            repo_name = repo_url.rstrip("/").split("/")[-1]
            repo = crud.get_repository_by_name(db, repo_name, owner_id=user_id)
            if repo:
                crud.update_repository_status(db, repo.id, "error", error_message=str(e))
        except:
            pass
    finally:
        db.close()


# ==================== QUERY ====================

@app.post("/query", response_model=QueryResponse)
async def query_codebase(
    request: QueryRequest,
    req: Request,
    user: Optional[User] = Depends(get_current_user_optional),
):
    sanitized, error = SecurityValidator.sanitize_query(request.question)
    if error:
        raise HTTPException(status_code=400, detail=error)

    filters = {}
    if request.repo_filter:
        filters["repo_name"] = request.repo_filter
    if request.file_extension:
        filters["extension"] = request.file_extension

    try:
        # Import here to avoid any circular issues
        from chains.rag_chain import CodeRAGChain
        
        # Create instance
        chain = CodeRAGChain()
        
        # Call the method
        result = await chain.ainvoke(sanitized, filters)

        sources = [
            Source(
                file_path=str(src.get("file_path", "unknown")),
                line_numbers=str(src.get("line_numbers", "?-?")),
                snippet=str(src.get("snippet", "")),
                score=float(src.get("score", 0)),
            )
            for src in result["sources"]
        ]

        return QueryResponse(answer=result["answer"], sources=sources)
        
    except Exception as e:
        print(f"Query error: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@app.get("/stats")
async def get_stats():
    try:
        stats = weaviate_manager.get_stats()
        return {
            "total_objects": stats.get("total_objects", 0),
            "collection_name": stats.get("collection_name", "CodeChunk"),
        }
    except Exception as e:
        return {"total_objects": 0, "collection_name": "CodeChunk", "error": str(e)}


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "weaviate": weaviate_manager.client.is_ready(),
        "version": "1.0.0",
        "indexed_repos": len(ingestion_jobs),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False,
        workers=1
    )