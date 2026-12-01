import argparse
import json
from configparser import ConfigParser

import pytest

from prettyconf import NOT_SET, Configuration, loaders, sources
from prettyconf.exceptions import InvalidConfigurationFileError, MissingSettingsSectionError, SourceNotFoundError
from prettyconf.formats import AbstractFormat, EnvFormat, IniFormat, JsonFormat, KeyValueFormat
from prettyconf.loaders import (
    AbstractConfigurationFileLoader,
    AbstractConfigurationLoader,
    CommandLine,
    EnvFile,
    IniFile,
    Loader,
    RecursiveSearch,
)
from prettyconf.sources import AbstractSource, CommandLineSource, EnvironmentSource, FileSource, ParameterStoreSource


class VaultSource(AbstractSource[str]):
    def __init__(self, secrets):
        self.secrets = secrets
        self.reads = 0

    def read(self) -> str:
        self.reads += 1
        return json.dumps(self.secrets)


class LockedVaultSource(AbstractSource[str]):
    def read(self) -> str:
        raise PermissionError('token rejected')


class MissingSource(AbstractSource[str]):
    def read(self) -> str:
        raise SourceNotFoundError('nothing here')


class ReversedFormat(AbstractFormat[str]):
    def parse(self, content: str):
        return {'CONTENT': content[::-1]}


class PagedClient:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def get_parameters_by_path(self, **arguments):
        self.calls.append(arguments)
        return self.pages[len(self.calls) - 1]


def test_file_source_reads_the_file(tmp_path):
    path = tmp_path / 'settings.txt'
    path.write_text('content')

    assert FileSource(path).read() == 'content'
    assert str(FileSource(path)) == str(path)


def test_file_source_reports_a_missing_file_and_a_directory_as_not_found(tmp_path):
    with pytest.raises(SourceNotFoundError):
        FileSource(tmp_path / 'missing.txt').read()

    with pytest.raises(SourceNotFoundError):
        FileSource(tmp_path).read()


def test_file_source_fails_with_a_file_that_is_not_text(tmp_path):
    path = tmp_path / 'binary'
    path.write_bytes(b'\xff\xfe\x00binary')

    with pytest.raises(InvalidConfigurationFileError, match='binary'):
        FileSource(path).read()


def test_environment_source_follows_the_environment(monkeypatch):
    values = EnvironmentSource().read()
    monkeypatch.setenv('ADDED_LATER', 'value')

    assert values['ADDED_LATER'] == 'value'


def test_command_line_source_drops_arguments_that_were_not_set():
    def parse_args():
        return argparse.Namespace(var=NOT_SET, other='spam')

    parser = argparse.ArgumentParser()
    parser.parse_args = parse_args

    assert CommandLineSource(parser).read() == {'other': 'spam'}


def test_parameter_store_source_follows_the_pages():
    client = PagedClient(
        [
            {'Parameters': [{'Name': '/api/DEBUG', 'Value': 'false'}], 'NextToken': 'token'},
            {'Parameters': [{'Name': '/api/HOST', 'Value': 'host_url'}]},
        ]
    )

    def get_client():
        return client

    assert ParameterStoreSource('/api', get_client).read() == {'DEBUG': 'false', 'HOST': 'host_url'}
    assert client.calls == [{'Path': '/api'}, {'Path': '/api', 'NextToken': 'token'}]


def test_key_value_format_returns_what_it_receives():
    values = {'KEY': 'value'}

    assert KeyValueFormat().parse(values) is values


def test_env_format():
    assert EnvFormat().parse('SPAM=eggs\nQUOTED="a b" # comment\n') == {'SPAM': 'eggs', 'QUOTED': 'a b'}


def test_ini_format_ignores_the_case_of_the_keys_like_inifile_always_did():
    values = IniFormat().parse('[settings]\ndebug = on\nFlag\nurl = %(debug)s/x\n')

    assert values['DEBUG'] == 'on'
    assert 'Debug' in values
    assert values['FLAG'] is None
    assert values['URL'] == 'on/x'
    assert 'MISSING' not in values


def test_json_format():
    assert JsonFormat().parse('{"HOST": "db", "PORT": 5432}') == {'HOST': 'db', 'PORT': 5432}


@pytest.mark.parametrize(
    ('content', 'reason'),
    [
        ('{not json', 'Invalid JSON content'),
        ('', 'Invalid JSON content'),
        ('[1, 2]', 'JSON content is not an object'),
        ('"text"', 'JSON content is not an object'),
    ],
)
def test_fail_invalid_json_format(content, reason):
    with pytest.raises(InvalidConfigurationFileError, match=reason):
        JsonFormat().parse(content)


def test_loader_accepts_a_format_written_by_the_user(tmp_path):
    path = tmp_path / 'word.txt'
    path.write_text('maps')

    assert Loader(FileSource(path), ReversedFormat())['CONTENT'] == 'spam'


def test_ini_format_reads_another_section():
    assert IniFormat('database').parse('[database]\nhost = db\n')['host'] == 'db'


def test_ini_format_errors_do_not_name_a_file():
    with pytest.raises(InvalidConfigurationFileError, match=r'^Invalid INI content$'):
        IniFormat().parse('[settings]\nkey = 1\nkey = 2\n')

    with pytest.raises(MissingSettingsSectionError, match=r'^Missing \[settings\] section$'):
        IniFormat().parse('[other]\nkey = 1\n')


def test_loader_joins_a_source_and_a_format():
    loader = Loader(VaultSource({'DATABASE_URL': 'postgres://db/app'}), JsonFormat(), str.upper)

    assert 'database_url' in loader
    assert loader['database_url'] == 'postgres://db/app'
    assert 'missing' not in loader
    with pytest.raises(KeyError):
        loader['missing']


def test_loader_keeps_the_name_as_given_by_default():
    loader = Loader(VaultSource({'region': 'sa-east-1'}), JsonFormat())

    assert loader['region'] == 'sa-east-1'
    assert 'REGION' not in loader


def test_loader_reads_the_source_once():
    source = VaultSource({'A': '1', 'B': '2'})
    loader = Loader(source, JsonFormat())

    assert (loader['A'], loader['B'], 'C' in loader) == ('1', '2', False)
    assert source.reads == 1


def test_loader_treats_a_source_that_is_not_there_as_an_empty_one():
    loader = Loader(MissingSource(), JsonFormat())

    assert not loader.check()
    assert 'TOKEN' not in loader
    with pytest.raises(KeyError):
        loader['TOKEN']


def test_loader_does_not_hide_the_failure_of_a_source():
    config = Configuration(loaders=[Loader(LockedVaultSource(), JsonFormat())])

    with pytest.raises(PermissionError, match='token rejected'):
        config('TOKEN', default='insecure-default')


def test_loader_names_the_source_when_the_content_is_invalid(tmp_path):
    path = tmp_path / 'secrets.json'
    path.write_text('{not json')

    with pytest.raises(InvalidConfigurationFileError, match=r'^Invalid JSON content in .*secrets\.json$'):
        Loader(FileSource(path), JsonFormat())['TOKEN']


def test_loader_works_in_the_chain_of_a_configuration(tmp_path, monkeypatch):
    path = tmp_path / 'secrets.json'
    path.write_text('{"TOKEN": "from-file", "ONLY_IN_FILE": "yes"}')
    monkeypatch.setenv('TOKEN', 'from-environment')
    config = Configuration(loaders=[loaders.Environment(), Loader(FileSource(path), JsonFormat())])

    assert config('TOKEN') == 'from-environment'
    assert config('ONLY_IN_FILE') == 'yes'
    assert config('TOKEN', wrapper=config.secret).reveal() == 'from-environment'


def test_loader_repr_names_the_source(tmp_path):
    assert repr(Loader(FileSource(tmp_path / 'x.env'), EnvFormat())) == f'Loader(source={tmp_path / "x.env"})'
    assert repr(Loader(EnvironmentSource(), KeyValueFormat())) == 'Loader(source=EnvironmentSource)'


def test_names_that_moved_are_still_importable_from_loaders():
    assert loaders.NOT_SET is sources.NOT_SET
    assert loaders.NotSet is sources.NotSet
    assert loaders.get_args is sources.get_args


def test_file_loaders_are_still_file_loaders(inifile, envfile):
    for loader in (IniFile(inifile), EnvFile(envfile)):
        assert isinstance(loader, AbstractConfigurationFileLoader)
        assert isinstance(loader, AbstractConfigurationLoader)


def test_inifile_format_parser_can_be_configured_before_the_file_is_read(tmp_path):
    path = tmp_path / 'settings.ini'
    path.write_text('[settings]\nDebug = on\n')
    loader = IniFile(path)
    loader.content_format.parser.optionxform = str

    assert loader['Debug'] == 'on'
    assert 'DEBUG' not in loader
    assert (loader.filename, loader.section) == (path, 'settings')


def test_inifile_parser_still_works_but_is_deprecated(tmp_path):
    path = tmp_path / 'settings.ini'
    path.write_text('[settings]\nDebug = on\n')
    loader = IniFile(path)

    with pytest.warns(DeprecationWarning, match=r'IniFile\.parser is deprecated.*content_format\.parser') as caught:
        loader.parser.optionxform = str

    assert caught[0].filename == __file__
    assert loader['Debug'] == 'on'
    assert 'DEBUG' not in loader

    replacement = ConfigParser()
    with pytest.warns(DeprecationWarning, match=r'IniFile\.parser'):
        loader.parser = replacement

    assert loader.content_format.parser is replacement


def test_envfile_configs_still_works_but_is_deprecated(tmp_path):
    path = tmp_path / '.env'
    path.write_text('SPAM=eggs\n')
    loader = EnvFile(path)

    with pytest.warns(DeprecationWarning, match=r'EnvFile\.configs is deprecated.*4\.0') as caught:
        assert loader.configs == {}

    assert caught[0].filename == __file__

    with pytest.warns(DeprecationWarning, match=r'EnvFile\.configs'):
        loader.configs['BEFORE'] = 'kept'

    assert (loader['before'], loader['spam']) == ('kept', 'eggs')

    with pytest.warns(DeprecationWarning, match=r'EnvFile\.configs'):
        assert loader.configs == {'BEFORE': 'kept', 'SPAM': 'eggs'}

    with pytest.warns(DeprecationWarning, match=r'EnvFile\.configs') as caught:
        loader.configs = {'SPAM': 'ham'}

    assert caught[0].filename == __file__
    assert loader['spam'] == 'ham'
    assert loader.filename == path


def test_command_line_configs_still_works_but_is_deprecated():
    def get_args(parser):
        return {'var': 'value'}

    loader = CommandLine(argparse.ArgumentParser(), get_args=get_args)

    with pytest.warns(DeprecationWarning, match=r'CommandLine\.configs is deprecated.*4\.0') as caught:
        loader.configs['added'] = 'by hand'

    assert caught[0].filename == __file__
    assert loader['added'] == 'by hand'

    with pytest.warns(DeprecationWarning, match=r'CommandLine\.configs'):
        loader.configs = {'var': 'replaced'}

    assert loader['var'] == 'replaced'
    assert 'added' not in loader


def test_loaders_do_not_use_their_own_deprecated_attributes(tmp_path, recwarn):
    inifile = tmp_path / 'settings.ini'
    inifile.write_text('[settings]\nDebug = on\n')
    envfile = tmp_path / '.env'
    envfile.write_text('SPAM=eggs\n')

    def get_args(parser):
        return {'var': 'value'}

    for loader, name in (
        (IniFile(inifile), 'debug'),
        (EnvFile(envfile), 'spam'),
        (CommandLine(argparse.ArgumentParser(), get_args=get_args), 'var'),
    ):
        assert loader.check()
        assert name in loader
        assert loader[name]
        assert repr(loader)

    assert Configuration(loaders=[RecursiveSearch(tmp_path, root_path=tmp_path)])('SPAM') == 'eggs'
    assert not recwarn.list


def test_command_line_reads_the_arguments_when_it_is_created():
    calls = []

    def get_args(parser):
        calls.append(parser)
        return {'var': 'value'}

    parser = argparse.ArgumentParser()
    loader = CommandLine(parser, get_args=get_args)

    assert calls == [parser]
    assert loader.parser is parser
    assert loader['var'] == 'value'
    assert calls == [parser]


def test_custom_loader_overriding_check_is_still_respected(tmp_path):
    class Disabled(EnvFile):
        def check(self):
            return False

    path = tmp_path / '.env'
    path.write_text('SPAM=eggs\n')

    assert 'SPAM' not in Disabled(path)
    with pytest.raises(KeyError):
        Disabled(path)['SPAM']
