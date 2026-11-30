"""Safe application errors; provider payloads are never passed to the UI."""


class MiniMindError(Exception):
    """Base application error."""


class ConfigurationError(MiniMindError):
    """Invalid or incomplete configuration."""


class LLMError(MiniMindError):
    """A Gemini request failed."""


class LLMAuthenticationError(LLMError):
    """Credentials or permissions were rejected."""


class LLMRateLimitError(LLMError):
    """The provider rejected the request due to quota or rate limits."""


class LLMTimeoutError(LLMError):
    """The provider request timed out."""


class LLMResponseError(LLMError):
    """The provider returned no usable response."""


class LLMServiceError(LLMError):
    """The provider could not complete the request."""


class LLMContinuationError(LLMServiceError):
    """Gemini rejected a request carrying tool observations."""


class ToolError(MiniMindError):
    """Controlled tool failure with a safe code and message."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
