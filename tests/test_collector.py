import threading
import traceback

import pytest

from prettyconf import Configuration, collect_errors
from prettyconf.exceptions import (
    ConfigurationError,
    ConfigurationGroupError,
    InvalidConfigurationError,
    InvalidConfigurationFileError,
    UnknownConfigurationError,
)
from prettyconf.loaders import AbstractConfigurationLoader, IniFile


class Constants(AbstractConfigurationLoader):
    def __init__(self, **values):
        self.values = values

    def __repr__(self):
        return 'Constants()'

    def __contains__(self, item):
        return item in self.values

    def __getitem__(self, item):
        return self.values[item]


class Unreachable(Constants):
    def __getitem__(self, item):
        raise PermissionError('token rejected')


@pytest.fixture
def config():
    return Configuration(loaders=[Constants(HOST='db.internal', WORKERS='s3cret')])


def messages(error):
    return [str(exception) for exception in error.value.exceptions]


def test_every_missing_or_invalid_setting_is_reported(config):
    def load_settings():
        with collect_errors():
            config('DATABASE_URL')
            config('HOST')
            config('WORKERS', cast=config.int)
            config('SECRET_KEY', wrapper=config.secret)
            config('PORT', default='s3cret', cast=config.int)

    with pytest.raises(ConfigurationGroupError) as error:
        load_settings()

    assert messages(error) == [
        "Configuration 'DATABASE_URL' not found",
        "Configuration 'WORKERS' is invalid: Value is not a valid integer",
        "Configuration 'SECRET_KEY' not found",
        "Configuration 'PORT' is invalid: Value is not a valid integer",
    ]


def test_message_lists_the_errors_without_the_rejected_values(config):
    def load_settings():
        with collect_errors():
            config('DATABASE_URL')
            config('WORKERS', cast=config.int)

    with pytest.raises(ConfigurationGroupError) as error:
        load_settings()

    assert str(error.value) == (
        'Missing or invalid settings:\n'
        "- Configuration 'DATABASE_URL' not found\n"
        "- Configuration 'WORKERS' is invalid: Value is not a valid integer"
    )
    assert 's3cret' not in ''.join(traceback.format_exception(error.value))


def test_valid_settings_are_returned_as_usual(config):
    with collect_errors():
        host = config('HOST')
        port = config('PORT', default='5432', cast=config.int)

    assert (host, port) == ('db.internal', 5432)


def test_first_error_is_raised_outside_of_the_block(config):
    with pytest.raises(ConfigurationGroupError), collect_errors():
        config('MISSING')

    with pytest.raises(UnknownConfigurationError):
        config('MISSING')


def test_errors_of_namespaces_and_of_other_configurations_are_reported(config):
    def load_settings():
        auth0 = config['AUTH0_']
        other = Configuration(loaders=[])

        with collect_errors():
            auth0('DOMAIN')
            config['AUTH0_']['API_']('TOKEN')
            other('OTHER')

    with pytest.raises(ConfigurationGroupError) as error:
        load_settings()

    assert messages(error) == [
        "Configuration 'AUTH0_DOMAIN' not found",
        "Configuration 'AUTH0_API_TOKEN' not found",
        "Configuration 'OTHER' not found",
    ]


@pytest.mark.parametrize('exception', [ConfigurationError, ExceptionGroup])
def test_group_can_be_caught_by_its_base_classes(config, exception):
    with pytest.raises(exception), collect_errors():
        config('MISSING')


def test_group_can_be_split_by_the_kind_of_error(config):
    def load_settings():
        with collect_errors():
            config('MISSING')
            config('WORKERS', cast=config.int)

    with pytest.raises(ConfigurationGroupError) as error:
        load_settings()

    missing, invalid = error.value.split(UnknownConfigurationError)

    assert isinstance(missing, ConfigurationGroupError)
    assert str(missing) == "Missing or invalid settings:\n- Configuration 'MISSING' not found"
    assert [type(exception) for exception in invalid.exceptions] == [InvalidConfigurationError]


def test_nested_block_leaves_its_errors_to_the_outer_one(config):
    def load_settings():
        with collect_errors():
            config('FIRST')
            with collect_errors():
                config('SECOND')
            config('THIRD')

    with pytest.raises(ConfigurationGroupError) as error:
        load_settings()

    assert messages(error) == [
        "Configuration 'FIRST' not found",
        "Configuration 'SECOND' not found",
        "Configuration 'THIRD' not found",
    ]


def test_code_that_fails_with_a_missing_setting_does_not_hide_the_errors(config):
    def load_settings():
        with collect_errors():
            config('FIRST')
            config('SECOND').split(',')
            config('THIRD')

    with pytest.raises(ConfigurationGroupError) as error:
        load_settings()

    assert messages(error) == ["Configuration 'FIRST' not found", "Configuration 'SECOND' not found"]
    assert isinstance(error.value.__cause__, AttributeError)
    assert 'AttributeError' in error.value.__notes__[0]


def test_failure_in_a_block_without_errors_to_report():
    with pytest.raises(ZeroDivisionError), collect_errors():
        raise ZeroDivisionError


def test_interruption_of_the_block_is_not_replaced(config):
    def load_settings():
        with collect_errors():
            config('MISSING')
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        load_settings()

    with pytest.raises(UnknownConfigurationError):
        config('MISSING')


def test_failure_of_a_loader_stops_the_block():
    config = Configuration(loaders=[Unreachable()])

    with pytest.raises(PermissionError, match='token rejected'), collect_errors():
        config('HOST', default='default')


def test_file_that_cannot_be_read_stops_the_block(tmp_path):
    inifile = tmp_path / 'settings.ini'
    inifile.write_text('not an ini file')
    config = Configuration(loaders=[IniFile(inifile)])

    with pytest.raises(InvalidConfigurationFileError), collect_errors():
        config('HOST', default='default')


def test_failure_of_a_loader_does_not_hide_the_errors_before_it(config):
    def load_settings():
        with collect_errors():
            config('MISSING')
            Configuration(loaders=[Unreachable()])('HOST')

    with pytest.raises(ConfigurationGroupError) as error:
        load_settings()

    assert messages(error) == ["Configuration 'MISSING' not found"]
    assert isinstance(error.value.__cause__, PermissionError)


def test_other_threads_still_get_the_first_error(config):
    errors = []

    def lookup():
        try:
            config('MISSING_IN_THE_THREAD')
        except UnknownConfigurationError as ex:
            errors.append(ex)

    with collect_errors():
        thread = threading.Thread(target=lookup)
        thread.start()
        thread.join()

    assert len(errors) == 1


def test_files_are_searched_from_the_module_with_the_block(env_config):
    config = Configuration()

    with collect_errors():
        assert config('ENVFILE') == 'Environment File Value'
