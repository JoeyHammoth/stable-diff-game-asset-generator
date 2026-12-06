"""Backend implementations of the single generation seam."""

from __future__ import annotations

from .base import (
    ArtifactRef,
    BackendProfile,
    CapabilityGap,
    DeviceInfo,
    GenerationBackend,
    JobHandle,
    JobReport,
    PollState,
    QueueState,
)
from .fake import DEFAULT_MODELS, DEFAULT_NODES, FakeBackend

__all__ = [
    "ArtifactRef",
    "DEFAULT_MODELS",
    "DEFAULT_NODES",
    "BackendProfile",
    "CapabilityGap",
    "DeviceInfo",
    "FakeBackend",
    "GenerationBackend",
    "JobHandle",
    "JobReport",
    "PollState",
    "QueueState",
]
