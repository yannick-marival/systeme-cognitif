"""Application layer for demand/supply opportunity investigation.

It consumes the Cognitive Kernel; it does not extend or bypass it.
"""

from .engine import OpportunityEngine, OpportunityError

__all__ = ["OpportunityEngine", "OpportunityError"]
