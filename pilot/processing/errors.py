"""Shared exception for the unified optical-SAR processing stage."""

from __future__ import annotations


class ProcessingError(RuntimeError):
    """The staged inputs cannot be processed under the approved recipe.

    Raised before any output is retained when an input is missing, its digest
    disagrees with the acquisition manifest, the approved recipe cannot be
    applied exactly once, or a required calibration/geolocation parse fails.
    """
