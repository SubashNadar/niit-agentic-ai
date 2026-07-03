# security.py
import os
import time
import requests
from typing import Dict, Any, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, jwk, JWTError

from dotenv import load_dotenv

load_dotenv()

# ========================================
# Auth0 Configuration
# ========================================
AUTH0_DOMAIN = os.getenv("AUTH0_DOMAIN")
API_AUDIENCE = os.getenv("API_AUDIENCE")
ROLE_NAMESPACE = os.getenv(
    "AUTH0_ROLE_NAMESPACE",
    "https://stateful-agent.com/roles",
)
ALGORITHMS = ["RS256"]

if not AUTH0_DOMAIN:
    raise ValueError("AUTH0_DOMAIN not found in .env file.")
if not API_AUDIENCE:
    raise ValueError("API_AUDIENCE not found in .env file.")

# ========================================
# JWKS Cache
# ========================================
jwks_cache: Dict[str, Any] = {"keys": [], "timestamp": 0}
CACHE_EXPIRY = 3600  # 1 hour


def get_jwks() -> Dict[str, Any]:
    """Fetch JWKS from Auth0 with caching."""
    global jwks_cache
    
    current_time = time.time()
    
    # Return cached JWKS if not expired
    if jwks_cache["keys"] and (current_time - jwks_cache["timestamp"]) < CACHE_EXPIRY:
        return {"keys": jwks_cache["keys"]}
    
    # Fetch fresh JWKS from Auth0
    try:
        jwks_url = f"https://{AUTH0_DOMAIN}/.well-known/jwks.json"
        response = requests.get(jwks_url, timeout=10)
        response.raise_for_status()
        
        jwks = response.json()
        jwks_cache["keys"] = jwks.get("keys", [])
        jwks_cache["timestamp"] = current_time
        
        return jwks
    except requests.RequestException as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch JWKS: {str(e)}"
        )


def get_unverified_header(token: str) -> Dict[str, Any]:
    """Extract the header from a JWT without verification."""
    try:
        return jwt.get_unverified_header(token)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token format"
        )


def get_signing_key(kid: str):
    """Get the signing key from JWKS by key ID."""
    jwks = get_jwks()
    
    for key in jwks.get("keys", []):
        if key.get("kid") == kid:
            return jwk.construct(key)
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Unable to find signing key"
    )


def validate_token(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())) -> Dict[str, Any]:
    """Validate Auth0 JWT token and extract claims."""
    token = credentials.credentials
    
    try:
        # Get the header to find the key ID
        header = get_unverified_header(token)
        kid = header.get("kid")
        
        if not kid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing key ID"
            )
        
        # Get the signing key
        signing_key = get_signing_key(kid)
        
        # Decode and verify the token
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=ALGORITHMS,
            audience=API_AUDIENCE,
            issuer=f"https://{AUTH0_DOMAIN}/",
            options={"verify_exp": True}
        )
        
        return payload
        
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )


def get_user_roles(payload: Dict[str, Any]) -> list:
    """Extract roles from token claims."""
    roles = payload.get(ROLE_NAMESPACE, [])
    return roles if isinstance(roles, list) else []


def require_user_role(payload: Dict[str, Any] = Depends(validate_token)) -> Dict[str, Any]:
    """Allow only users with the 'user' role to access chat."""
    roles = get_user_roles(payload)
    if "user" not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: 'user' role required",
        )
    return payload

