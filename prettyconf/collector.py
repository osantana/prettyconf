from contextvars import ContextVar

from .exceptions import ConfigurationError, ConfigurationGroupError

collected_errors: ContextVar[list[ConfigurationError] | None] = ContextVar('collected_errors', default=None)


class ErrorCollector:
    def __init__(self):
        self._token = None

    def __enter__(self):
        if collected_errors.get() is None:
            self._token = collected_errors.set([])

    def __exit__(self, exception_type, exception, exception_traceback):
        if self._token is None:
            return

        errors = collected_errors.get()
        collected_errors.reset(self._token)
        self._token = None

        if not errors:
            return

        if exception is not None and not isinstance(exception, Exception):
            return

        group = ConfigurationGroupError('Missing or invalid settings', errors)
        if exception is not None:
            group.add_note(
                f'{exception_type.__name__} stopped the block before its end, so other settings may have errors too.'
            )

        raise group from exception


def collect_errors():
    return ErrorCollector()
