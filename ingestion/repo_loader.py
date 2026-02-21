"""
Repository loading and document ingestion.
"""

import os
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional, Callable
from dataclasses import dataclass

from langchain.schema import Document
from langchain_community.document_loaders import TextLoader, PythonLoader

from config.settings import settings
from utils.security import SecurityValidator
from ingestion.file_filter import file_filter


@dataclass
class RepoMetadata:
    name: str
    url: str
    local_path: Path
    total_files: int = 0
    total_size_bytes: int = 0


class RepositoryLoader:
    def __init__(self, clone_dir: Optional[Path] = None):
        self.clone_dir = clone_dir or settings.REPO_CLONE_DIR
        self.clone_dir.mkdir(parents=True, exist_ok=True)
    
    def _clone_repository(self, url: str, target_dir: Path) -> None:
        cmd = [
            "git", "clone",
            "--depth", "1",
            "--single-branch",
            url,
            str(target_dir)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        if result.returncode != 0:
            raise RuntimeError(f"Git clone failed: {result.stderr}")
    
    def _load_single_file(self, file_path: Path, repo_name: str) -> Optional[Document]:
        try:
            # Use PythonLoader for .py files, TextLoader for everything else
            if file_path.suffix == '.py':
                loader = PythonLoader(str(file_path))
            else:
                # TextLoader handles all text files including .md, .json, .yaml, etc.
                loader = TextLoader(str(file_path), encoding='utf-8')
            
            docs = loader.load()
            
            if not docs:
                return None
            
            doc = docs[0]
            doc.metadata.update({
                "file_path": str(file_path.relative_to(self.clone_dir)),
                "filename": file_path.name,
                "extension": file_path.suffix,
                "repo_name": repo_name,
                "absolute_path": str(file_path),
            })
            
            return doc
            
        except Exception as e:
            # Log error but continue processing other files
            print(f"Error loading {file_path}: {e}")
            return None
    
    async def load_repository(self, url: str, progress_callback: Optional[Callable] = None):
        is_valid, error = SecurityValidator.validate_github_url(url)
        if not is_valid:
            raise ValueError(f"Invalid URL: {error}")
        
        size_ok, size_error = await SecurityValidator.check_repo_size(url)
        if not size_ok:
            raise ValueError(f"Size check failed: {size_error}")
        
        repo_name = url.rstrip('/').split('/')[-1]
        target_dir = self.clone_dir / f"{repo_name}_{os.urandom(4).hex()}"
        
        try:
            self._clone_repository(url, target_dir)
            
            files_to_process = file_filter.filter_directory_tree(target_dir)
            
            documents = []
            total_files = len(files_to_process)
            
            for idx, file_path in enumerate(files_to_process):
                doc = self._load_single_file(file_path, repo_name)
                if doc:
                    documents.append(doc)
                
                if progress_callback:
                    progress_callback(idx + 1, total_files)
            
            metadata = RepoMetadata(
                name=repo_name,
                url=url,
                local_path=target_dir,
                total_files=total_files,
                total_size_bytes=sum(f.stat().st_size for f in files_to_process if f.exists())
            )
            
            return documents, metadata
            
        except Exception as e:
            if target_dir.exists():
                shutil.rmtree(target_dir, ignore_errors=True)
            raise e
    
    def cleanup(self, metadata: RepoMetadata) -> None:
        if metadata.local_path.exists():
            shutil.rmtree(metadata.local_path, ignore_errors=True)