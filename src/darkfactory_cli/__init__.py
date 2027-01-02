"""DarkFactory agent-native domain CLI (ADR-028, Fatia 2)."""

from src.darkfactory_cli.app import build_parser, main
from src.darkfactory_cli.catalog import build_registry

__all__ = ["build_parser", "build_registry", "main"]
