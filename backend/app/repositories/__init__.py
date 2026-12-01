"""Repository layer: all MongoDB access, one class per collection.

``ports.py`` defines the abstract ports services depend on; ``mongo/``
provides the PyMongo implementations and collection bootstrapping. Wired by
``core.wiring``; services see only the ports.
"""
