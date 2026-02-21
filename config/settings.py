"""
Configuration management using Pydantic Settings.
Why: Centralized config ensures consistency across environment-based overrides.
"""

import os
from pathlib import Path
from typing import List, Optional
from pydantic import Field, validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Production-grade configuration with validation.
    All sensitive values come from environment variables.
    """
    
    # Application
    APP_NAME: str = "Codebase RAG Assistant"
    DEBUG: bool = Field(default=False, env="DEBUG")
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")
    
    # API Configuration
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    API_WORKERS: int = 1
    
    # Database
    DATABASE_URL: str = Field(default="sqlite:///./code_rag.db", env="DATABASE_URL")
    
    # Email Configuration
    SMTP_SERVER: str = Field(default="smtp.gmail.com", env="SMTP_SERVER")
    SMTP_PORT: int = Field(default=587, env="SMTP_PORT")
    SMTP_USER: str = Field(default="", env="SMTP_USER")
    SMTP_PASS: str = Field(default="", env="SMTP_PASS")
    FROM_EMAIL: str = Field(default="", env="FROM_EMAIL")
    FROM_NAME: str = Field(default="Codebase RAG", env="FROM_NAME")
    
    
    # GitHub Configuration
    GITHUB_TOKEN: str = Field(default="", env="GITHUB_TOKEN")

    # Google OAuth
    GOOGLE_CLIENT_ID: str = Field(default="", env="GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET: str = Field(default="", env="GOOGLE_CLIENT_SECRET")
    SECRET_KEY: str = Field(default="your-secret-key", env="SECRET_KEY")
    
    # JWT Configuration - ADD THIS SECTION
    JWT_SECRET_KEY: str = Field(
        default="your-jwt-secret-key-change-this-in-production", 
        env="JWT_SECRET_KEY"
    )
    ACCESS_TOKEN_EXPIRE_DAYS: int = Field(default=7, env="ACCESS_TOKEN_EXPIRE_DAYS")

    # Security
    MAX_REPO_SIZE_MB: int = Field(default=500, env="MAX_REPO_SIZE_MB")
    ALLOWED_EXTENSIONS: List[str] = [
        # Python & Backend
        ".py", ".pyw", ".pyi",
        # JavaScript/TypeScript & Frontend
        ".js", ".mjs", ".cjs",
        ".ts", ".tsx", ".mts", ".cts",
        ".jsx", ".tsx",
        # Web
        ".html", ".htm", ".xhtml",
        ".css", ".scss", ".sass", ".less",
        ".vue", ".svelte",
        # Config/Data
        ".json", ".jsonc", ".json5",
        ".yaml", ".yml",
        ".toml", ".ini", ".cfg",
        ".xml", ".svg",
        # Documentation
        ".md", ".mdx", ".rst", ".txt",
        # Other Languages
        ".java", ".kt", ".scala",
        ".go", ".rs", ".rb", ".php",
        ".swift", ".m", ".mm",
        ".cpp", ".c", ".h", ".hpp",
        ".cs", ".fs",
        ".r", ".pl", ".lua",
        # Shell/Scripts
        ".sh", ".bash", ".zsh", ".fish", ".ps1",
        ".bat", ".cmd",
        # SQL/Database
        ".sql", ".prisma",
        # Docker/DevOps
        ".dockerfile", "Dockerfile",
        ".env", ".env.example",
        # GraphQL
        ".graphql", ".gql",
    ]
    BLOCKED_PATTERNS: List[str] = [
        "node_modules", ".git", "venv", ".venv",
        "__pycache__", ".pytest_cache", "dist",
        "build", ".idea", ".vscode", "*.min.js",
        "*.pyc", ".DS_Store"
    ]
    
    # Weaviate Configuration
    WEAVIATE_URL: str = Field(default="http://localhost:8080", env="WEAVIATE_URL")
    WEAVIATE_API_KEY: Optional[str] = Field(default=None, env="WEAVIATE_API_KEY")
    WEAVIATE_COLLECTION_NAME: str = "CodeChunk"
    
    # Vector Search Configuration
    VECTOR_DIMENSION: int = 768
    HNSW_EF_CONSTRUCTION: int = 128
    HNSW_EF: int = 64
    HNSW_MAX_CONNECTIONS: int = 64
    
    # Retrieval Configuration
    TOP_K_RETRIEVAL: int = 5
    HYBRID_ALPHA: float = 0.75
    SIMILARITY_THRESHOLD: float = 0.7
    
    # Embedding Model
    EMBEDDING_MODEL: str = "BAAI/bge-base-en-v1.5"
    EMBEDDING_DEVICE: str = Field(default="cpu", env="EMBEDDING_DEVICE")
    EMBEDDING_BATCH_SIZE: int = 32
    
    # LLM Configuration (Ollama/Qwen)
    OLLAMA_BASE_URL: str = Field(default="http://localhost:11434", env="OLLAMA_BASE_URL")
    QWEN_MODEL: str = Field(default="qwen2.5:7b", env="QWEN_MODEL")
    QWEN_TEMPERATURE: float = 0.1
    QWEN_MAX_TOKENS: int = 1024
    QWEN_CONTEXT_WINDOW: int = 32768
    
    # Chunking Configuration
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    MAX_CHUNK_SIZE: int = 2000
    
    # Paths
    REPO_CLONE_DIR: Path = Path("./temp_repos")
    EVALUATION_DATA_PATH: Path = Path("./evaluation/test_queries.json")
    
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    @validator("REPO_CLONE_DIR", "EVALUATION_DATA_PATH", pre=True)
    def create_directories(cls, v):
        """Ensure directories exist."""
        path = Path(v)
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @validator("HYBRID_ALPHA")
    def validate_alpha(cls, v):
        """Ensure alpha is between 0 and 1."""
        if not 0 <= v <= 1:
            raise ValueError("HYBRID_ALPHA must be between 0 and 1")
        return v


# Global settings instance
settings = Settings()