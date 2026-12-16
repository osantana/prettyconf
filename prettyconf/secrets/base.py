from collections.abc import Callable
from typing import Any

from prettyconf.exceptions import InvalidConfigurationFileError
from prettyconf.sources import AbstractSource


class AbstractSecret(AbstractSource[str]):
    def __init__(self, secret_id: str, get_client: Callable[[], Any]):
        self.secret_id = secret_id
        self.get_client = get_client

    def __str__(self):
        return self.secret_id

    def _decode(self, content: bytes) -> str:
        try:
            return content.decode()
        except UnicodeDecodeError:
            raise InvalidConfigurationFileError(f'Secret {self.secret_id} is not text') from None
