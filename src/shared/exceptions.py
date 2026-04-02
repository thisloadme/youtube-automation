"""Custom exception types for the YouTube Automation System."""


class PipelineError(Exception):
    """Base class for pipeline-level errors."""


class StageExecutionError(PipelineError):
    """Raised when a pipeline stage fails."""


class AuthenticationError(PipelineError):
    """Raised when API authentication fails."""


class ResourceNotFoundError(PipelineError):
    """Raised when a required resource is missing."""
