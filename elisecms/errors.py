class MalformedTomlError(Exception):
    """Raised when a TOML file cannot be parsed."""


class MissingKeyError(ValueError):
    """Raised when FR/EN content keys are not strictly aligned."""


class InvalidContentReferenceError(ValueError):
    """Raised when content references a page that is not routable."""


class SchemaValidationError(ValueError):
    """Raised when the shared content schema contract is missing or invalid."""
