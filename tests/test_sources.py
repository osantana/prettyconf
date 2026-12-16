import argparse
import datetime
import json

import pytest

from prettyconf import NOT_SET, Configuration, loaders, sources
from prettyconf.exceptions import InvalidConfigurationFileError, MissingSettingsSectionError, SourceNotFoundError
from prettyconf.formats import AbstractFormat, EnvFormat, IniFormat, JsonFormat, KeyValueFormat, TomlFormat
from prettyconf.loaders import (
    AbstractConfigurationFileLoader,
    AbstractConfigurationLoader,
    CommandLine,
    EnvFile,
    IniFile,
    Loader,
)
from prettyconf.sources import (
    AbstractSource,
    CommandLineSource,
    DirectorySource,
    EnvironmentSource,
    FileSource,
    ParameterStoreSource,
)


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


def test_ini_format_forgets_what_is_not_in_the_content_anymore():
    ini_format = IniFormat()
    ini_format.parser.optionxform = str
    ini_format.parser.read_dict({'settings': {'Configured': 'before'}})

    first = ini_format.parse('[DEFAULT]\nShared = 1\n[settings]\nKept = 1\nRemoved = 1\n')
    second = ini_format.parse('[settings]\nKept = 2\n')

    assert sorted(first) == ['Configured', 'Kept', 'Removed', 'Shared']
    assert dict(second) == {'Configured': 'before', 'Kept': '2'}
    assert ini_format.parser['settings']['Kept'] == '2'

    with pytest.raises(MissingSettingsSectionError):
        IniFormat('other').parse('[settings]\n')


def test_inifile_parser_can_be_used_after_the_file_is_read(inifile):
    loader = IniFile(inifile)
    parser = loader.content_format.parser

    assert loader['KEY'] == 'Value'
    assert parser['settings']['KEY'] == 'Value'
    assert loader.content_format.parser is parser


def test_attributes_deprecated_in_3_2_are_gone(tmp_path):
    def get_args(parser):
        return {'var': 'value'}

    assert not hasattr(IniFile(tmp_path / 'settings.ini'), 'parser')
    assert not hasattr(EnvFile(tmp_path / '.env'), 'configs')
    assert not hasattr(CommandLine(argparse.ArgumentParser(), get_args=get_args), 'configs')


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
    assert 'missing' not in loader
    assert calls == [parser]


class Clock(Loader):
    now = 0.0

    def _now(self):
        return self.now


def test_loader_reads_the_source_again_after_its_ttl():
    source = VaultSource({'STAGE': 'first'})
    loader = Clock(source, JsonFormat(), ttl=datetime.timedelta(minutes=5))

    assert loader['STAGE'] == 'first'
    source.secrets = {'STAGE': 'rotated'}

    loader.now = 299
    assert loader['STAGE'] == 'first'
    assert source.reads == 1

    loader.now = 300
    assert loader['STAGE'] == 'rotated'
    assert source.reads == 2

    loader.now = 599
    assert 'STAGE' in loader
    assert source.reads == 2


def test_loader_without_ttl_never_reads_the_source_again():
    source = VaultSource({'STAGE': 'first'})
    loader = Clock(source, JsonFormat())

    assert loader['STAGE'] == 'first'
    loader.now = 10.0**12
    assert loader['STAGE'] == 'first'
    assert source.reads == 1


def test_fail_loader_ttl_given_by_position():
    with pytest.raises(TypeError):
        Loader(VaultSource({}), JsonFormat(), str, datetime.timedelta(minutes=5))  # ty: ignore[too-many-positional-arguments]


def test_loader_reports_the_failure_of_a_refresh():
    class FailingLater(VaultSource):
        def read(self) -> str:
            if self.reads:
                raise PermissionError('token expired')

            return super().read()

    loader = Clock(FailingLater({'STAGE': 'first'}), JsonFormat(), ttl=datetime.timedelta(seconds=1))

    assert loader['STAGE'] == 'first'
    loader.now = 2
    with pytest.raises(PermissionError, match='token expired'):
        loader['STAGE']


def test_directory_source_reads_one_file_per_setting(tmp_path):
    (tmp_path / 'db_host').write_text('db.internal\n')
    (tmp_path / 'api_key').write_text('abc')
    (tmp_path / '.hidden').write_text('no')
    (tmp_path / '..data').mkdir()
    (tmp_path / 'nested').mkdir()
    (tmp_path / 'nested' / 'inner').write_text('no')
    values = DirectorySource(tmp_path).read()

    assert values['db_host'] == 'db.internal'
    assert values['api_key'] == 'abc'
    assert sorted(values) == ['api_key', 'db_host']
    assert len(values) == 2
    assert 'db_host' in values
    assert str(DirectorySource(tmp_path)) == str(tmp_path)


@pytest.mark.parametrize('name', ['missing', '.hidden', '..data', 'nested', 'nested/inner', '../outside', ''])
def test_directory_source_only_answers_for_the_files_in_it(tmp_path, name):
    directory = tmp_path / 'secrets'
    directory.mkdir()
    (directory / '.hidden').write_text('no')
    (directory / '..data').mkdir()
    (directory / 'nested').mkdir()
    (directory / 'nested' / 'inner').write_text('no')
    (tmp_path / 'outside').write_text('no')
    values = DirectorySource(directory).read()

    assert name not in values
    with pytest.raises(KeyError):
        values[name]


def test_directory_source_sees_a_secret_that_was_rotated(tmp_path):
    rotating = tmp_path / 'STAGE'
    rotating.write_text('first')
    loader = Loader(DirectorySource(tmp_path), KeyValueFormat())

    assert loader['STAGE'] == 'first'
    rotating.write_text('rotated')
    (tmp_path / 'ADDED').write_text('later')

    assert loader['STAGE'] == 'rotated'
    assert loader['ADDED'] == 'later'


def test_directory_source_keeps_everything_but_the_line_break_at_the_end(tmp_path):
    (tmp_path / 'KEY').write_text('  two\nlines  \r\n\n')

    assert DirectorySource(tmp_path).read()['KEY'] == '  two\nlines  '


def test_directory_source_does_not_read_a_file_to_say_it_exists(tmp_path):
    (tmp_path / 'KEYSTORE').write_bytes(b'\xff\xfe\x00binary')
    values = DirectorySource(tmp_path).read()

    assert 'KEYSTORE' in values
    with pytest.raises(InvalidConfigurationFileError, match='KEYSTORE'):
        values['KEYSTORE']


def test_directory_that_does_not_exist_is_skipped(tmp_path):
    with pytest.raises(SourceNotFoundError):
        DirectorySource(tmp_path / 'missing').read()

    config = Configuration(loaders=[Loader(DirectorySource(tmp_path / 'missing'), KeyValueFormat())])
    assert config('TOKEN', default='fallback') == 'fallback'


def test_directory_source_in_a_configuration(tmp_path):
    (tmp_path / 'db_password').write_text('hunter2\n')
    config = Configuration(loaders=[Loader(DirectorySource(tmp_path), KeyValueFormat(), str.lower)])

    assert config('DB_PASSWORD', wrapper=config.secret).reveal() == 'hunter2'


def test_toml_format():
    values = TomlFormat().parse('debug = true\nport = 8080\nhosts = ["a", "b"]\n')

    assert values == {'debug': True, 'port': 8080, 'hosts': ['a', 'b']}


def test_toml_format_reads_a_table():
    content = '[project]\nname = "spam"\n\n[tool.myapp]\ndebug = true\n\n[tool.myapp.database]\nhost = "db"\n'

    assert TomlFormat('tool.myapp').parse(content)['debug'] is True
    assert TomlFormat('tool.myapp.database').parse(content) == {'host': 'db'}
    assert TomlFormat('project').parse(content) == {'name': 'spam'}


@pytest.mark.parametrize('table', ['tool.other', 'missing', 'project.name', 'tool.myapp.debug.deeper'])
def test_fail_toml_format_without_the_table(table):
    content = '[project]\nname = "spam"\n\n[tool.myapp]\ndebug = true\n'

    with pytest.raises(MissingSettingsSectionError, match=rf'^Missing \[{table}\] table$'):
        TomlFormat(table).parse(content)


def test_fail_invalid_toml_format():
    with pytest.raises(InvalidConfigurationFileError, match=r'^Invalid TOML content$'):
        TomlFormat().parse('debug = \n')


def test_toml_values_reach_the_casts_already_typed(tmp_path):
    path = tmp_path / 'pyproject.toml'
    path.write_text('[tool.myapp]\ndebug = true\nport = 8080\ntimeout = 30\nhosts = ["a", "b"]\n')
    config = Configuration(loaders=[Loader(FileSource(path), TomlFormat('tool.myapp'))])

    assert config('debug', cast=config.boolean) is True
    assert config('port', cast=config.int) == 8080
    assert config('timeout', cast=config.timedelta) == datetime.timedelta(seconds=30)
    assert config('hosts') == ['a', 'b']


def test_toml_loader_names_the_file_when_the_table_is_missing(tmp_path):
    (tmp_path / 'pyproject.toml').write_text('[project]\nname = "spam"\n')
    loader = Loader(FileSource(tmp_path / 'pyproject.toml'), TomlFormat('tool.myapp'))

    with pytest.raises(MissingSettingsSectionError, match=r'pyproject\.toml'):
        loader['debug']


def test_custom_loader_overriding_check_is_still_respected(tmp_path):
    class Disabled(EnvFile):
        def check(self):
            return False

    path = tmp_path / '.env'
    path.write_text('SPAM=eggs\n')

    assert 'SPAM' not in Disabled(path)
    with pytest.raises(KeyError):
        Disabled(path)['SPAM']
