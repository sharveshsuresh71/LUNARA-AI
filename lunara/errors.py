"""User-facing error types. Messages here are safe to show in the UI."""


class LunaraError(Exception):
    """Base class. `user_message` is what the interface displays."""

    def __init__(self, user_message: str, detail: str | None = None):
        super().__init__(user_message)
        self.user_message = user_message
        self.detail = detail  # technical detail for logs only; never contains document text


class DocumentError(LunaraError):
    pass


class ProviderError(LunaraError):
    pass


class ProviderNotConfigured(ProviderError):
    pass


class MalformedOutput(LunaraError):
    pass
