"""Test package for the travel_planner project.

Tests are written to run without network access: they stub the LLM and
``RunnableWithMessageHistory`` where needed so that unit tests can
exercise the chain, prompt, and session-store logic in isolation.
"""
