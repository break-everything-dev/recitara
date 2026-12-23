"""Talks to the background service, and starts it if need be."""

from recitara.client.calls import ServiceGoneError, Versioned
from recitara.client.client import Client, ServiceLost
from recitara.client.starting import connect

__all__ = ["Client", "ServiceGoneError", "ServiceLost", "Versioned", "connect"]
