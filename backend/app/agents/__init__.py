"""The four agents: profiler, flow analyst, narrative writer and critic.

Each has a deterministic template version (``template_investigators.py``,
``template_writers.py``) and a live LLM version (``live_investigators.py``,
``live_writers.py``) that falls back to its template. ``suite.py`` picks which
to use, ``flow_tools.py`` holds the read-only tools, and ``prompts/`` holds the
versioned prompt files. Invoked by graph nodes.
"""
