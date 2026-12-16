try:
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import KeyVaultSecretIdentifier, SecretClient
except ImportError:
    DefaultAzureCredential = KeyVaultSecretIdentifier = SecretClient = None  # ty: ignore[invalid-assignment]

from .base import AbstractSecret


class AzureSecret(AbstractSecret):
    def __init__(self, secret_id, get_client=None):
        super().__init__(secret_id, get_client or self._create_client)

    def _create_client(self):
        if not SecretClient:
            raise RuntimeError(
                'AzureSecret requires [azure] feature. Please install it: "pip install prettyconf[azure]"'
            )

        vault_url = KeyVaultSecretIdentifier(self.secret_id).vault_url
        return SecretClient(vault_url=vault_url, credential=DefaultAzureCredential())

    def read(self) -> str:
        client = self.get_client()
        identifier = KeyVaultSecretIdentifier(self.secret_id)
        return client.get_secret(identifier.name, identifier.version).value or ''
