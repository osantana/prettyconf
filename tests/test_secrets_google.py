import types

import pytest

from prettyconf import Configuration
from prettyconf.exceptions import InvalidConfigurationFileError
from prettyconf.loaders import SecretLoader
from prettyconf.secrets import google
from prettyconf.secrets.google import GoogleSecret

secretmanager = pytest.importorskip('google.cloud.secretmanager')
exceptions = pytest.importorskip('google.api_core.exceptions')

SECRET_ID = 'projects/my-project/secrets/app/versions/latest'  # noqa: S105


class FakeClient:
    def __init__(self, data=b'', error=None):
        self.data = data
        self.error = error
        self.names = []

    def access_secret_version(self, *, name):
        self.names.append(name)
        if self.error:
            raise self.error

        return secretmanager.AccessSecretVersionResponse(name=name, payload={'data': self.data})


def configuration(client):
    def get_client():
        return client

    return Configuration(loaders=[SecretLoader(GoogleSecret(SECRET_ID, get_client))])


def test_read_secret():
    client = FakeClient('{"HOST": "coração", "PORT": 5432}'.encode())
    config = configuration(client)

    assert config('HOST') == 'coração'
    assert config('PORT', cast=config.int) == 5432
    assert client.names == [SECRET_ID]


def test_fail_secret_that_is_not_text():
    config = configuration(FakeClient(b'\xff\xfe'))

    with pytest.raises(InvalidConfigurationFileError, match=SECRET_ID):
        config('HOST', default='default')


@pytest.mark.parametrize('error', [exceptions.NotFound('no secret'), exceptions.PermissionDenied('no access')])
def test_fail_secret_that_cannot_be_read(error):
    config = configuration(FakeClient(error=error))

    with pytest.raises(type(error)):
        config('HOST', default='default')


def test_client_is_created_by_the_first_lookup(monkeypatch):
    clients = []

    def create_client():
        clients.append(FakeClient(b'{"HOST": "db.internal"}'))
        return clients[-1]

    monkeypatch.setattr(google, 'secretmanager', types.SimpleNamespace(SecretManagerServiceClient=create_client))
    loader = SecretLoader(GoogleSecret(SECRET_ID))

    assert repr(loader) == f'SecretLoader(source={SECRET_ID})'
    assert clients == []
    assert loader['HOST'] == 'db.internal'
    assert len(clients) == 1
