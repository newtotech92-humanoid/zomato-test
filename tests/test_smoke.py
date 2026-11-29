"""Smoke tests for package import and app factory."""

from src.app import create_app, main


def test_import_app() -> None:
    assert callable(main)
    assert callable(create_app)
