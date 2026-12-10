"""Fachada: é só isto que os outros contextos importam."""

from app.identidade.api import principal_atual
from app.identidade.principal import Principal

__all__ = ["Principal", "principal_atual"]
