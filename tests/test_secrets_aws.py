import boto3
import pytest
from botocore.exceptions import ClientError, NoRegionError
from botocore.stub import Stubber

from prettyconf import Configuration
from prettyconf.exceptions import InvalidConfigurationFileError
from prettyconf.loaders import SecretLoader
from prettyconf.secrets.aws import AwsSecret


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
def config(secrets_client):
    def get_client():
        return secrets_client

    return Configuration(loaders=[SecretLoader(AwsSecret('prod/app', get_client))])


def add_secret(secrets_manager, **content):
    secrets_manager.add_response('get_secret_value', content, {'SecretId': 'prod/app'})


def test_read_secret(secrets_manager, config):
    add_secret(secrets_manager, SecretString='{"HOST": "db.internal", "PORT": 5432}')

    assert config('HOST') == 'db.internal'
    assert config('PORT', cast=config.int) == 5432


def test_read_binary_secret(secrets_manager, config):
    add_secret(secrets_manager, SecretBinary='{"HOST": "coração"}'.encode())

    assert config('HOST') == 'coração'


def test_fail_binary_secret_that_is_not_text(secrets_manager, config):
    add_secret(secrets_manager, SecretBinary=b'\xff\xfe')

    with pytest.raises(InvalidConfigurationFileError, match='prod/app'):
        config('HOST', default='default')


@pytest.mark.parametrize('code', ['ResourceNotFoundException', 'AccessDeniedException'])
def test_fail_secret_that_cannot_be_read(secrets_manager, config, code):
    secrets_manager.add_client_error('get_secret_value', code)

    with pytest.raises(ClientError, match=code):
        config('HOST', default='default')


def test_client_is_not_created_before_the_first_lookup(aws_not_configured):
    assert repr(SecretLoader(AwsSecret('prod/app'))) == 'SecretLoader(source=prod/app)'


def test_region_is_left_to_boto3(aws_not_configured, monkeypatch):
    monkeypatch.setenv('AWS_DEFAULT_REGION', 'sa-east-1')

    client = AwsSecret('prod/app').get_client()

    assert client.meta.service_model.service_name == 'secretsmanager'
    assert client.meta.region_name == 'sa-east-1'


def test_fail_region_not_set_anywhere(aws_not_configured):
    config = Configuration(loaders=[SecretLoader(AwsSecret('prod/app'))])

    with pytest.raises(NoRegionError):
        config('HOST', default='default')
