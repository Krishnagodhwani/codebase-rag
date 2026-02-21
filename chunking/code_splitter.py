"""
Language-aware code chunking strategies.
"""

import ast
from typing import List, Optional
from pathlib import Path
from dataclasses import dataclass

from langchain.schema import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter, Language

from config.settings import settings 


@dataclass
class ChunkMetadata:
    line_start: int
    line_end: int
    entity_type: str
    entity_name: Optional[str] = None


class CodeSplitter:
    def __init__(self):
        self.language_splitters = {
            '.py': Language.PYTHON,
            '.js': Language.JS,
            '.ts': Language.TS,
        }
        
        self.fallback_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,  # Now settings is defined
            chunk_overlap=settings.CHUNK_OVERLAP,
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )
    
    def _extract_python_structure(self, code: str, file_path: str) -> List[Document]:
        try:
            tree = ast.parse(code)
            chunks = []
            lines = code.split('\n')
            
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    start_line = node.lineno
                    end_line = node.end_lineno or start_line
                    
                    block_lines = lines[start_line-1:end_line]
                    block_content = '\n'.join(block_lines)
                    
                    if len(block_content.strip()) < 50:
                        continue
                    
                    chunk = Document(
                        page_content=block_content,
                        metadata={
                            "line_start": start_line,
                            "line_end": end_line,
                            "entity_type": "function" if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else "class",
                            "entity_name": node.name,
                            "file_path": file_path,
                        }
                    )
                    chunks.append(chunk)
            
            if not chunks:
                chunks = self._fallback_split(code, file_path)
            
            return chunks
            
        except SyntaxError:
            return self._fallback_split(code, file_path)
    
    def _fallback_split(self, content: str, file_path: str, extension: str = "") -> List[Document]:
        language = self.language_splitters.get(extension)
        
        if language:
            splitter = RecursiveCharacterTextSplitter.from_language(
                language=language,
                chunk_size=settings.CHUNK_SIZE,
                chunk_overlap=settings.CHUNK_OVERLAP
            )
        else:
            splitter = self.fallback_splitter
        
        chunks = splitter.create_documents([content])
        
        line_offset = 1
        for chunk in chunks:
            chunk.metadata.update({
                "file_path": file_path,
                "extension": extension,
                "entity_type": "code_block",
                "line_start": line_offset,
                "line_end": line_offset + chunk.page_content.count('\n')
            })
            line_offset += chunk.page_content.count('\n') - settings.CHUNK_OVERLAP
        
        return chunks
    
    def split_documents(self, documents: List[Document]) -> List[Document]:
        all_chunks = []
        
        for doc in documents:
            content = doc.page_content
            file_path = doc.metadata.get("file_path", "unknown")
            extension = doc.metadata.get("extension", "")
            
            if extension == ".py":
                chunks = self._extract_python_structure(content, file_path)
            else:
                chunks = self._fallback_split(content, file_path, extension)
            
            for chunk in chunks:
                for key, value in doc.metadata.items():
                    if key not in chunk.metadata:
                        chunk.metadata[key] = value
                
                chunk.metadata.setdefault("filename", Path(file_path).name)
                chunk.metadata.setdefault("repo_name", doc.metadata.get("repo_name", "unknown"))
                chunk.metadata["chunk_id"] = f"{file_path}:{chunk.metadata.get('line_start', 0)}"
            
            all_chunks.extend(chunks)
        
        all_chunks = [
            chunk for chunk in all_chunks 
            if len(chunk.page_content.strip()) > 100
        ]
        
        return all_chunks
    
    def merge_small_chunks(self, chunks: List[Document], min_size: int = 500) -> List[Document]:
        if not chunks:
            return chunks
        
        merged = []
        current_merge = None
        
        for chunk in chunks:
            content_size = len(chunk.page_content)
            
            if content_size < min_size and current_merge is None:
                current_merge = chunk
            elif content_size < min_size and current_merge is not None:
                if (current_merge.metadata.get("file_path") == 
                    chunk.metadata.get("file_path")):
                    current_merge.page_content += "\n\n" + chunk.page_content
                    current_merge.metadata["line_end"] = chunk.metadata.get("line_end")
                else:
                    merged.append(current_merge)
                    current_merge = chunk
            else:
                if current_merge is not None:
                    merged.append(current_merge)
                    current_merge = None
                merged.append(chunk)
        
        if current_merge is not None:
            merged.append(current_merge)
        
        return merged