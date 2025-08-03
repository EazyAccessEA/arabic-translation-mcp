"""
Enhanced Authentication module for MCP system
"""

from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import jwt
import os
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from .logging_config import setup_logging

logger = setup_logging("mcp_auth")

# Service authentication tokens (simplified for development)
SERVICE_TOKENS = {
    "ingestion": "mcp-ingestion-secure-token",
    "ocr": "mcp-ocr-secure-token", 
    "translation": "mcp-translation-secure-token",
    "layout": "mcp-layout-secure-token",
    "review": "mcp-review-secure-token",
    "ui": "mcp-ui-secure-token"
}

class AuthManager:
    """Enhanced authentication manager for MCP services"""
    
    def __init__(self, secret_key: str = None):
        self.secret_key = secret_key or os.getenv("MCP_SECRET_KEY", "mcp-arabic-translation-secret")
        self.algorithm = "HS256"
        self.security = HTTPBearer(auto_error=False)
    
    def create_token(self, data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """Create JWT token"""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(hours=24)  # Longer for service tokens
        to_encode.update({"exp": expire, "iat": datetime.utcnow()})
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt
    
    def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify JWT token"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return payload
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            raise HTTPException(status_code=401, detail="Token expired")
        except jwt.PyJWTError as e:
            logger.warning(f"Invalid token: {str(e)}")
            raise HTTPException(status_code=401, detail="Invalid token")
    
    def verify_service_token(self, token: str) -> Optional[str]:
        """Verify simple service token and return service name"""
        for service_name, service_token in SERVICE_TOKENS.items():
            if token == service_token:
                logger.info(f"Service authenticated: {service_name}")
                return service_name
        return None
    
    async def authenticate_service(self, credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False))) -> Optional[str]:
        """Authenticate service with optional auth"""
        if not credentials:
            return None
        
        token = credentials.credentials
        
        # Try service token first (simpler)
        service_name = self.verify_service_token(token)
        if service_name:
            return service_name
        
        # Try JWT token
        try:
            payload = self.verify_token(token)
            return payload.get("service", "unknown")
        except HTTPException:
            logger.warning(f"Authentication failed for token: {token[:10]}...")
            return None
    
    async def require_auth(self, credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())) -> str:
        """Require authentication (raises exception if fails)"""
        token = credentials.credentials
        
        # Try service token first
        service_name = self.verify_service_token(token)
        if service_name:
            return service_name
        
        # Try JWT token
        payload = self.verify_token(token)
        return payload.get("service", "authenticated")
    
    def is_internal_endpoint(self, path: str) -> bool:
        """Check if endpoint is internal (no auth required)"""
        internal_paths = {"/health", "/stats", "/docs", "/redoc", "/openapi.json", "/"}
        return path in internal_paths


# Global auth manager instance
auth_manager = AuthManager() 