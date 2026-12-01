"""Ports (abstract interfaces) that services depend on instead of a database.

Implemented by the classes in ``repositories/mongo/`` and consumed by
``services/``. The protocols carry no database types, so the service layer
never imports PyMongo. Add a new port here when a service needs a new kind of
storage access.
"""

from __future__ import annotations

from typing import Protocol

__all__ = ["HealthProbe"]


class HealthProbe(Protocol):
    """A lightweight liveness check against a backing dependency.

    Implemented by ``repositories.mongo.health_probe.MongoHealthProbe`` and
    consumed by ``services.system_service.SystemService``.
    """

    async def ping(self) -> None:
        """Check that the dependency answers.

        Raises:
            DependencyUnavailable: If the dependency cannot be reached or
                rejects the check.
        """
        ...
