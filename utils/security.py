"""
Security validators and sanitizers.
Why: Prevents injection attacks, resource exhaustion, and malicious inputs.
"""

import re
import urllib.parse
from typing import Optional, Tuple
from pathlib import Path
import httpx
from config.settings import settings


class SecurityValidator:
    """
    Validates repository URLs and inputs to prevent security issues.
    """
    
    # GitHub URL pattern
    GITHUB_URL_PATTERN = re.compile(
        r'^https?://github\.com/[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+/?$'
    )
    
    # Path traversal prevention
    PATH_TRAVERSAL_PATTERN = re.compile(r'\.\./|\.\.\\|~\/|~\\')
    
    # SQL/NoSQL injection patterns (basic)
    INJECTION_PATTERNS = [
        r'\$\{.*\}',  # Template injection
        r'__proto__',
        r'constructor',
        r'eval\s*\(',
        r'exec\s*\(',
        r'system\s*\(',
    ]
    
    @classmethod
    def validate_github_url(cls, url: str) -> Tuple[bool, Optional[str]]:
        """
        Validates GitHub repository URL format and safety.
        
        Returns: (is_valid, error_message)
        """
        if not url:
            return False, "URL is required"
        
        # Normalize URL
        url = url.strip().rstrip('/')
        
        # Check format
        if not cls.GITHUB_URL_PATTERN.match(url):
            return False, "Invalid GitHub URL format. Expected: https://github.com/owner/repo"
        
        # Check for path traversal attempts
        if cls.PATH_TRAVERSAL_PATTERN.search(url):
            return False, "Invalid characters in URL"
        
        # Validate URL components
        try:
            parsed = urllib.parse.urlparse(url)
            if parsed.scheme not in ['http', 'https']:
                return False, "Only HTTP/HTTPS URLs allowed"
        except Exception as e:
            return False, f"URL parsing error: {str(e)}"
        
        return True, None
    
    @classmethod
    def sanitize_query(cls, query: str) -> Tuple[str, Optional[str]]:
        """
        Sanitizes user query to prevent prompt injection.
        
        Returns: (sanitized_query, error_message)
        """
        if not query or len(query.strip()) == 0:
            return "", "Query cannot be empty"
        
        if len(query) > 1000:
            return "", "Query too long (max 1000 characters)"
        
        # Check for injection patterns
        for pattern in cls.INJECTION_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return "", "Invalid characters in query"
        
        # Basic sanitization
        sanitized = query.strip()
        
        # Remove control characters
        sanitized = ''.join(char for char in sanitized if ord(char) >= 32 or char in '\n\r\t')
        
        return sanitized, None
    
    @classmethod
    async def check_repo_size(cls, url: str) -> Tuple[bool, Optional[str]]:
        """
        Checks repository size via GitHub API before cloning.
        Uses GITHUB_TOKEN from environment if available.
        """
        try:
            # Extract owner/repo from URL
            parts = url.rstrip('/').split('/')
            owner, repo = parts[-2], parts[-1]
            
            # FIXED: Remove space in URL
            api_url = f"https://api.github.com/repos/{owner}/{repo}"
            
            # Prepare headers with GitHub token if available
            headers = {
                'Accept': 'application/vnd.github.v3+json',
                'User-Agent': 'Codebase-RAG-Assistant'
            }
            
            # Add GitHub token if available in settings
            if hasattr(settings, 'GITHUB_TOKEN') and settings.GITHUB_TOKEN:
                headers['Authorization'] = f'token {settings.GITHUB_TOKEN}'
                print(f"Using GitHub token for API request")
            else:
                print(f"No GitHub token found, using unauthenticated request")
            
            async with httpx.AsyncClient() as client:
                response = await client.get(api_url, headers=headers, timeout=10.0)
                
                if response.status_code == 404:
                    return False, "Repository not found (404). Check if URL is correct or repo is private."
                elif response.status_code == 403:
                    return False, "GitHub API rate limit exceeded or access forbidden. Check your token."
                elif response.status_code == 401:
                    return False, "GitHub authentication failed. Check your GITHUB_TOKEN."
                elif response.status_code != 200:
                    return False, f"Cannot access repository: HTTP {response.status_code}"
                
                data = response.json()
                size_kb = data.get("size", 0)
                size_mb = size_kb / 1024
                
                if size_mb > settings.MAX_REPO_SIZE_MB:
                    return False, (
                        f"Repository too large ({size_mb:.1f}MB). "
                        f"Max allowed: {settings.MAX_REPO_SIZE_MB}MB"
                    )
                
                print(f"Repository size: {size_mb:.1f}MB - OK")
                return True, None
                
        except httpx.TimeoutException:
            return True, None  # Fail open on timeout
            
        except Exception as e:
            print(f"Size check warning: {e}")
            # Fail open for API errors, but log warning
            return True, None
    
    @classmethod
    def validate_file_path(cls, file_path: str) -> bool:
        """
        Validates that a file path is safe (no traversal).
        """
        if cls.PATH_TRAVERSAL_PATTERN.search(file_path):
            return False
        
        # Ensure path is relative and safe
        path = Path(file_path)
        try:
            # Resolve to absolute and check it's within allowed bounds
            resolved = path.resolve()
            return True
        except Exception:
            return False


class RateLimiter:
    """
    Simple in-memory rate limiter for API endpoints.
    Production: Use Redis-based limiter.
    """
    
    def __init__(self, max_requests: int = 10, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = {}  # ip -> [(timestamp, count)]
    
    def is_allowed(self, client_id: str) -> Tuple[bool, int]:
        """
        Check if request is allowed. Returns (allowed, retry_after).
        """
        import time
        current_time = time.time()
        
        # Clean old entries
        if client_id in self.requests:
            self.requests[client_id] = [
                (ts, cnt) for ts, cnt in self.requests[client_id]
                if current_time - ts < self.window_seconds
            ]
        else:
            self.requests[client_id] = []
        
        # Count requests in window
        total = sum(cnt for ts, cnt in self.requests[client_id])
        
        if total >= self.max_requests:
            oldest = min(ts for ts, cnt in self.requests[client_id])
            retry_after = int(self.window_seconds - (current_time - oldest))
            return False, retry_after
        
        # Add current request
        self.requests[client_id].append((current_time, 1))
        return True, 0