"""
File filtering logic for repository ingestion.
Why: Centralizes all filtering decisions (security, relevance, performance).
"""

import os
import fnmatch
from pathlib import Path
from typing import List, Set, Optional, Callable
from dataclasses import dataclass

from config.settings import settings


@dataclass
class FilterResult:
    """Result of filtering operation."""
    should_process: bool
    reason: Optional[str] = None  # Why file was skipped (for debugging)


class FileFilter:
    """
    Multi-layer file filtering system.
    Applies security, size, type, and content filters.
    """
    
    def __init__(self):
        self.blocked_patterns: List[str] = settings.BLOCKED_PATTERNS
        self.allowed_extensions: Set[str] = set(settings.ALLOWED_EXTENSIONS)
        self.max_file_size_bytes: int = 1_000_000  # 1MB default
        
        # Compiled patterns for performance
        self._compiled_patterns = [
            fnmatch.translate(pattern) for pattern in self.blocked_patterns
        ]
        
        # Binary file signatures to skip
        self._binary_signatures = [
            b'\x89PNG',  # PNG
            b'\xff\xd8\xff',  # JPEG
            b'PK\x03\x04',  # ZIP/JAR
            b'\x25\x50\x44\x46',  # PDF
        ]
    
    def should_process(self, file_path: Path) -> FilterResult:
        """
        Main entry point: Apply all filters in sequence.
        Short-circuit on first failure for performance.
        """
        # 1. Security: Path traversal check
        if self._contains_traversal(file_path):
            return FilterResult(False, "path_traversal_detected")
        
        # 2. Check blocked directories/patterns
        if self._matches_blocked_pattern(file_path):
            return FilterResult(False, "blocked_pattern")
        
        # 3. Check file extension
        if not self._has_allowed_extension(file_path):
            return FilterResult(False, "extension_not_allowed")
        
        # 4. Check file size
        size_check = self._check_file_size(file_path)
        if not size_check.should_process:
            return size_check
        
        # 5. Check if binary
        if self._is_binary(file_path):
            return FilterResult(False, "binary_file")
        
        # 6. Check if readable text
        if not self._is_readable_text(file_path):
            return FilterResult(False, "not_readable_text")
        
        return FilterResult(True)
    
    def _contains_traversal(self, file_path: Path) -> bool:
        """
        Detect path traversal attempts (../, ..\\, etc.).
        Security critical: Prevents accessing files outside repo.
        """
        path_str = str(file_path)
        
        # Check for traversal patterns
        traversal_patterns = ['../', '..\\', '/..', '\\..', '~', '%2e%2e']
        return any(pattern in path_str for pattern in traversal_patterns)
    
    def _matches_blocked_pattern(self, file_path: Path) -> bool:
        """
        Check if path matches any blocked pattern (node_modules, .git, etc.).
        Uses fnmatch for glob-style patterns.
        """
        path_str = str(file_path)
        parts = file_path.parts
        
        # Check each directory component
        for part in parts:
            for pattern in self.blocked_patterns:
                if fnmatch.fnmatch(part, pattern):
                    return True
                # Also check if pattern is in path (for substrings like 'node_modules')
                if pattern in part and pattern != '':
                    return True
        
        return False
    
    def _has_allowed_extension(self, file_path: Path) -> bool:
        """Check if file has an allowed extension."""
        return file_path.suffix.lower() in self.allowed_extensions
    
    def _check_file_size(self, file_path: Path) -> FilterResult:
        """
        Check if file size is within limits.
        Prevents loading multi-GB files into memory.
        """
        try:
            size = file_path.stat().st_size
            
            if size == 0:
                return FilterResult(False, "empty_file")
            
            if size > self.max_file_size_bytes:
                return FilterResult(False, f"file_too_large ({size} bytes)")
            
            return FilterResult(True)
            
        except OSError as e:
            return FilterResult(False, f"stat_error: {e}")
    
    def _is_binary(self, file_path: Path) -> bool:
        """
        Detect binary files by checking magic bytes.
        More reliable than extension checking.
        """
        try:
            with open(file_path, 'rb') as f:
                header = f.read(20)
                
                for signature in self._binary_signatures:
                    if header.startswith(signature):
                        return True
                
                # Check for null bytes (common in binary files)
                if b'\x00' in header:
                    return True
                
                return False
                
        except Exception:
            return True  # Assume binary if can't read
    
    def _is_readable_text(self, file_path: Path) -> bool:
        """
        Verify file is valid UTF-8 text.
        Prevents encoding errors during processing.
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                f.read(1024)  # Sample first 1KB
            return True
        except UnicodeDecodeError:
            return False
        except Exception:
            return False
    
    def filter_directory_tree(self, root_path: Path) -> List[Path]:
        """
        Walk directory and return list of files that pass all filters.
        """
        valid_files = []
        
        for dirpath, dirnames, filenames in os.walk(root_path):
            # Filter directories in-place to prevent walking into blocked dirs
            dirnames[:] = [
                d for d in dirnames 
                if not self._matches_blocked_pattern(Path(dirpath) / d)
            ]
            
            for filename in filenames:
                file_path = Path(dirpath) / filename
                result = self.should_process(file_path)
                
                if result.should_process:
                    valid_files.append(file_path)
        
        return valid_files
    
    def get_filter_stats(self, files: List[Path]) -> dict:
        """
        Analyze why files were filtered (useful for debugging).
        """
        stats = {
            "total": len(files),
            "accepted": 0,
            "rejected": 0,
            "reasons": {}
        }
        
        for file_path in files:
            result = self.should_process(file_path)
            if result.should_process:
                stats["accepted"] += 1
            else:
                stats["rejected"] += 1
                reason = result.reason or "unknown"
                stats["reasons"][reason] = stats["reasons"].get(reason, 0) + 1
        
        return stats


# Global instance
file_filter = FileFilter()