"""Compatibility entry point for existing Kaggle and Uvicorn commands."""
from backend.app import create_app

app = create_app(mode="live")
