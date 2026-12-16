import datetime

import pytest

from prettyconf import Configuration
from prettyconf.exceptions import InvalidConfigurationFileError
from prettyconf.formats import EnvFormat
from prettyconf.loaders import SecretLoader
from prettyconf.secrets import aws, azure, google
from prettyconf.sources import AbstractSource, FileSource

AZURE_SECRET_ID = 'https://vault.vault.azure.net/secrets/app'  # noqa: S105


class VaultSecret(AbstractSource[str]):
    def __init__(self, content):
        self.content = content

    def read(self) -> str:
        return self.content


def test_secret_is_a_json_object_by_default():
    config = Configuration(loaders=[SecretLoader(VaultSecret('{"HOST": "db.internal", "PORT": 5432}'))])

    assert config('HOST') == 'db.internal'
    assert config('PORT', cast=config.int) == 5432
    assert config('MISSING', default='default') == 'default'


def test_secret_in_another_format():
    assert SecretLoader(VaultSecret('HOST=db.internal\n'), EnvFormat())['HOST'] == 'db.internal'


def test_secret_loader_takes_the_other_options_of_a_loader():
    loader = SecretLoader(VaultSecret('{"host": "db.internal"}'), var_format=str.lower, ttl=datetime.timedelta(0))

    assert loader['HOST'] == 'db.internal'

    loader.source.content = '{"host": "rotated.internal"}'
    assert loader['HOST'] == 'rotated.internal'


def test_secret_loader_repr_names_the_secret(tmp_path):
    assert repr(SecretLoader(FileSource(tmp_path / 'app.json'))) == f'SecretLoader(source={tmp_path / "app.json"})'


def test_fail_secret_that_is_not_json():
    config = Configuration(loaders=[SecretLoader(VaultSecret('s3cret'))])

    with pytest.raises(InvalidConfigurationFileError, match='VaultSecret') as error:
        config('HOST', default='default')

    assert 's3cret' not in str(error.value)


@pytest.mark.parametrize(
    ('module', 'sdk', 'secret', 'feature'),
    [
        (aws, 'boto3', aws.AwsSecret('prod/app'), 'aws'),
        (google, 'secretmanager', google.GoogleSecret('projects/app/secrets/app/versions/latest'), 'google'),
        (azure, 'SecretClient', azure.AzureSecret(AZURE_SECRET_ID), 'azure'),
    ],
)
def test_fail_sdk_not_installed(monkeypatch, module, sdk, secret, feature):
    monkeypatch.setattr(module, sdk, None)
    config = Configuration(loaders=[SecretLoader(secret)])

    with pytest.raises(RuntimeError, match=rf'prettyconf\[{feature}\]'):
        config('HOST', default='default')
