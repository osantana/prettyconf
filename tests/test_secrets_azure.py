import pytest

from prettyconf import Configuration
from prettyconf.exceptions import InvalidConfigurationFileError
from prettyconf.loaders import SecretLoader
from prettyconf.secrets.azure import AzureSecret

secrets = pytest.importorskip('azure.keyvault.secrets')
exceptions = pytest.importorskip('azure.core.exceptions')
pytest.importorskip('azure.identity')

SECRET_ID = 'https://my-vault.vault.azure.net/secrets/app'  # noqa: S105


class FakeClient:
    def __init__(self, value=None, error=None):
        self.value = value
        self.error = error
        self.calls = []

    def get_secret(self, name, version=None):
        self.calls.append((name, version))
        if self.error:
            raise self.error

        return secrets.KeyVaultSecret(secrets.SecretProperties(), self.value)


def configuration(client, secret_id=SECRET_ID):
    def get_client():
        return client

    return Configuration(loaders=[SecretLoader(AzureSecret(secret_id, get_client))])


@pytest.mark.parametrize(
    ('secret_id', 'call'),
    [
        (SECRET_ID, ('app', None)),
        (f'{SECRET_ID}/0123abcd', ('app', '0123abcd')),
    ],
)
def test_read_secret(secret_id, call):
    client = FakeClient('{"HOST": "db.internal", "PORT": 5432}')
    config = configuration(client, secret_id)

    assert config('HOST') == 'db.internal'
    assert config('PORT', cast=config.int) == 5432
    assert client.calls == [call]


def test_fail_secret_without_a_value():
    config = configuration(FakeClient(None))

    with pytest.raises(InvalidConfigurationFileError, match=SECRET_ID):
        config('HOST', default='default')


@pytest.mark.parametrize(
    'error', [exceptions.ResourceNotFoundError('no secret'), exceptions.ClientAuthenticationError('no access')]
)
def test_fail_secret_that_cannot_be_read(error):
    config = configuration(FakeClient(error=error))

    with pytest.raises(type(error)):
        config('HOST', default='default')


@pytest.mark.parametrize('secret_id', ['app', 'https://my-vault.vault.azure.net'])
def test_fail_secret_id_that_is_not_the_url_of_a_secret(secret_id):
    config = Configuration(loaders=[SecretLoader(AzureSecret(secret_id))])

    with pytest.raises(ValueError, match='not a valid ID'):
        config('HOST', default='default')


def test_client_uses_the_vault_of_the_secret():
    client = AzureSecret(SECRET_ID).get_client()

    assert isinstance(client, secrets.SecretClient)
    assert client.vault_url == 'https://my-vault.vault.azure.net'
