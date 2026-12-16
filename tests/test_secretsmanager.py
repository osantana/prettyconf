import boto3
import pytest
from botocore.exceptions import ClientError, NoRegionError
from botocore.stub import Stubber

from prettyconf import Configuration, sources
from prettyconf.exceptions import InvalidConfigurationFileError
from prettyconf.formats import EnvFormat, JsonFormat
from prettyconf.loaders import Loader
from prettyconf.sources import SecretsManagerSource


@pytest.fixture
def secrets_client():
    return boto3.client(
        'secretsmanager',
        region_name='us-east-1',
        aws_access_key_id='test',
        aws_secret_access_key='test',  # noqa: S106
    )


@pytest.fixture
def secrets_manager(secrets_client):
    with Stubber(secrets_client) as stubber:
        yield stubber
        stubber.assert_no_pending_responses()


@pytest.fixture
def source(secrets_client):
    def get_client():
        return secrets_client

    return SecretsManagerSource('prod/app', get_client)


def add_secret(secrets_manager, **content):
    secrets_manager.add_response('get_secret_value', content, {'SecretId': 'prod/app'})


def test_read_secret(secrets_manager, source):
    add_secret(secrets_manager, SecretString='{"HOST": "db.internal", "PORT": 5432}')
    config = Configuration(loaders=[Loader(source, JsonFormat())])

    assert config('HOST') == 'db.internal'
    assert config('PORT', cast=config.int) == 5432
    assert config('MISSING', default='default') == 'default'


def test_read_secret_in_another_format(secrets_manager, source):
    add_secret(secrets_manager, SecretString='HOST=db.internal\n')

    assert Loader(source, EnvFormat())['HOST'] == 'db.internal'


def test_read_binary_secret(secrets_manager, source):
    add_secret(secrets_manager, SecretBinary='{"HOST": "coração"}'.encode())

    assert Loader(source, JsonFormat())['HOST'] == 'coração'


def test_fail_binary_secret_that_is_not_text(secrets_manager, source):
    add_secret(secrets_manager, SecretBinary=b'\xff\xfe')
    config = Configuration(loaders=[Loader(source, JsonFormat())])

    with pytest.raises(InvalidConfigurationFileError, match='prod/app'):
        config('HOST', default='default')


def test_fail_invalid_content_names_the_secret_and_hides_its_value(secrets_manager, source):
    add_secret(secrets_manager, SecretString='s3cret')
    config = Configuration(loaders=[Loader(source, JsonFormat())])

    with pytest.raises(InvalidConfigurationFileError, match='prod/app') as error:
        config('HOST', default='default')

    assert 's3cret' not in str(error.value)


@pytest.mark.parametrize('code', ['ResourceNotFoundException', 'AccessDeniedException'])
def test_fail_secret_that_cannot_be_read(secrets_manager, source, code):
    secrets_manager.add_client_error('get_secret_value', code)
    config = Configuration(loaders=[Loader(source, JsonFormat())])

    with pytest.raises(ClientError, match=code):
        config('HOST', default='default')


def test_client_is_not_created_before_the_first_lookup(aws_not_configured):
    loader = Loader(SecretsManagerSource('prod/app'), JsonFormat())

    assert repr(loader) == 'Loader(source=prod/app)'


def test_region_is_left_to_boto3(aws_not_configured, monkeypatch):
    monkeypatch.setenv('AWS_DEFAULT_REGION', 'sa-east-1')

    client = SecretsManagerSource('prod/app').get_client()

    assert client.meta.service_model.service_name == 'secretsmanager'
    assert client.meta.region_name == 'sa-east-1'


def test_fail_region_not_set_anywhere(aws_not_configured):
    config = Configuration(loaders=[Loader(SecretsManagerSource('prod/app'), JsonFormat())])

    with pytest.raises(NoRegionError):
        config('HOST', default='default')


def test_fail_boto3_not_installed(monkeypatch):
    monkeypatch.setattr(sources, 'boto3', None)
    config = Configuration(loaders=[Loader(SecretsManagerSource('prod/app'), JsonFormat())])

    with pytest.raises(RuntimeError, match=r'prettyconf\[aws\]'):
        config('HOST', default='default')
