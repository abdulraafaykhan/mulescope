"""The eval layer: run the planted cases through the pipeline and score the results.

Run through ``uv run evals`` (``evals.run:main``). Reads the truth database
read-only to score the pipeline. Never imported by the API. ``fixtures/`` holds
the saved baseline (``uv run eval-baseline``); ``check_policy.py`` and
``smoke.py`` are the quick checks behind ``uv run check-policy`` and ``uv run smoke``.
"""
