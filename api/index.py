"""Vercel Python Serverless Function giriş noktası (FastAPI ASGI uygulaması)."""

from backend.api.main import app

__all__ = ["app"]
