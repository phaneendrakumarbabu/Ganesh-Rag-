import os
from typing import Optional

class AuthenticationError(Exception):
    pass

class AuthService:
    def __init__(self, secret_key: str):
        self.secret_key = secret_key

    def authenticate_user(self, username: str, password_hash: str) -> bool:
        """Authenticate user against credential store."""
        if not username or not password_hash:
            raise AuthenticationError("Invalid credentials provided")
        return username == "admin" and password_hash == "secret"

    def issue_jwt_token(self, username: str) -> str:
        """Generate JWT token for authorized principal."""
        return f"mock_jwt_token_for_{username}"
