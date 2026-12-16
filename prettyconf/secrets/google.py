try:
    from google.cloud import secretmanager
except ImportError:
    secretmanager = None  # ty: ignore[invalid-assignment]

from .base import AbstractSecret


def create_client():
    if not secretmanager:
        raise RuntimeError(
            'GoogleSecret requires [google] feature. Please install it: "pip install prettyconf[google]"'
        )

    return secretmanager.SecretManagerServiceClient()


class GoogleSecret(AbstractSecret):
    def __init__(self, secret_id, get_client=create_client):
        super().__init__(secret_id, get_client)

    def read(self) -> str:
        response = self.get_client().access_secret_version(name=self.secret_id)
        return self._decode(response.payload.data)
