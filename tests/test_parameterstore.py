import importlib
import sys
from unittest import mock

import pytest
from botocore.exceptions import BotoCoreError

from prettyconf.loaders import AwsParameterStore

PARAMETER_RESPONSE = {
    'Parameters': [
        {
            'Name': 'DEBUG',
            'Type': 'String',
            'Value': 'false',
        },
        {
            'Name': 'HOST',
            'Type': 'String',
            'Value': 'host_url',
        },
    ],
}

PARAMETER_RESPONSE_FIRST_PAGE = {
    'Parameters': [
        {
            'Name': '/api/DEBUG',
            'Type': 'String',
            'Value': 'false',
        },
    ],
    'NextToken': 'token',
}

PARAMETER_RESPONSE_LAST_PAGE = {
    'Parameters': [
        {
            'Name': '/api/HOST',
            'Type': 'String',
            'Value': 'host_url',
        },
    ],
}


@pytest.fixture
def boto_not_installed():
    sys.modules['boto3'] = None
    importlib.reload(sys.modules['prettyconf.loaders'])
    yield
    sys.modules.pop('boto3')
    importlib.reload(sys.modules['prettyconf.loaders'])


def test_create_loader_boto_not_installed(boto_not_installed):
    with pytest.raises(RuntimeError):
        AwsParameterStore()


def client_region(loader):
    client = loader.source.get_client()
    return client.meta.region_name


def test_region_left_out_is_us_east_1_and_deprecated(monkeypatch):
    monkeypatch.setenv('AWS_DEFAULT_REGION', 'sa-east-1')

    with pytest.warns(DeprecationWarning, match=r"region_name uses 'us-east-1'.*4\.0.*AWS_DEFAULT_REGION") as caught:
        loader = AwsParameterStore()

    assert caught[0].filename == __file__
    assert loader.region_name == 'us-east-1'
    assert client_region(loader) == 'us-east-1'


def test_region_given_is_not_deprecated(monkeypatch, recwarn):
    monkeypatch.setenv('AWS_DEFAULT_REGION', 'sa-east-1')

    assert client_region(AwsParameterStore(region_name='eu-west-1')) == 'eu-west-1'
    assert client_region(AwsParameterStore('/', None, None, 'eu-west-1')) == 'eu-west-1'
    assert client_region(AwsParameterStore(region_name=None)) == 'sa-east-1'
    assert [warning for warning in recwarn if warning.category is DeprecationWarning] == []


@mock.patch('prettyconf.loaders.boto3')
def test_basic_config(mock_boto):
    mock_boto.client.return_value.get_parameters_by_path.return_value = PARAMETER_RESPONSE
    config = AwsParameterStore(region_name='us-east-1')

    assert 'HOST' in config
    assert config['HOST'] == 'host_url'
    assert repr(config).startswith('AwsParameterStore(path=')
    mock_boto.client.return_value.get_parameters_by_path.assert_called_with(Path='/')


@mock.patch('prettyconf.loaders.boto3')
def test_basic_config_response_paginated(mock_boto):
    mock_boto.client.return_value.get_parameters_by_path.side_effect = [
        PARAMETER_RESPONSE_FIRST_PAGE,
        PARAMETER_RESPONSE_LAST_PAGE,
    ]
    config = AwsParameterStore(path='/api', region_name='us-east-1')

    assert 'HOST' in config
    assert 'DEBUG' in config
    assert config['HOST'] == 'host_url'
    assert config['DEBUG'] == 'false'
    assert mock_boto.client.return_value.get_parameters_by_path.call_count == 2
    mock_boto.client.return_value.get_parameters_by_path.assert_called_with(NextToken='token', Path='/api')


@mock.patch('prettyconf.loaders.boto3')
def test_fail_missing_config(mock_boto):
    mock_boto.client.return_value.get_parameters_by_path.return_value = PARAMETER_RESPONSE
    config = AwsParameterStore(region_name='us-east-1')

    assert 'DATABASE_URL' not in config
    with pytest.raises(KeyError):
        assert config['DATABASE_URL']


@mock.patch('prettyconf.loaders.boto3')
def test_parameter_store_access_fail(mock_boto):
    mock_boto.client.return_value.get_parameters_by_path.side_effect = BotoCoreError
    config = AwsParameterStore(region_name='us-east-1')

    with pytest.raises(BotoCoreError):
        assert 'DATABASE_URL' not in config

    with pytest.raises(BotoCoreError):
        assert config['DATABASE_URL']
