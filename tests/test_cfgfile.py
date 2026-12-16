import traceback

import pytest

from prettyconf import Configuration
from prettyconf.exceptions import InvalidConfigurationFileError, MissingSettingsSectionError
from prettyconf.loaders import IniFile, RecursiveSearch


def test_basic_config_object(inifile):
    config = IniFile(inifile)

    assert repr(config) == f'IniFile("{inifile}")'


def test_fail_no_settings_section_in_ini_file(files_path):
    with pytest.raises(MissingSettingsSectionError, match=r'invalid_section\.ini'):
        return IniFile(files_path / 'invalid_section.ini')['some_value']


def test_config_file_parsing(inifile):
    config = IniFile(inifile)

    assert config['KEY'] == 'Value'
    assert config['KEY_EMPTY'] == ''
    assert config['HASH_CONTENT'] == "Foo 'Bar # Baz' Value"
    assert config['PERCENT_ESCAPED'] == '%'
    assert config['IGNORE_SPACE'] == 'text'
    assert config['SINGLE_QUOTE_SPACE'] == "' text'"
    assert config['DOUBLE_QUOTE_SPACE'] == '" text"'
    assert config['UPDATED'] == 'text'
    assert 'COMMENTED_KEY' not in config
    assert 'INVALID_KEY' not in config
    assert 'OTHER_INVALID_KEY' not in config


def test_skip_missing_key(inifile):
    with pytest.raises(KeyError):
        return IniFile(inifile)['some_value']


def test_fail_invalid_ini_file(files_path):
    config = IniFile(files_path / 'invalid_chars.cfg')

    with pytest.raises(InvalidConfigurationFileError, match=r'invalid_chars\.cfg'):
        return config['some_value']

    with pytest.raises(InvalidConfigurationFileError, match=r'invalid_chars\.cfg'):
        return 'some_value' in config


@pytest.mark.parametrize(
    'content',
    [
        '[settings]\nkey = 1\nkey = 2\n',
        '[settings]\nkey = 1\n[settings]\nother = 2\n',
        '[settings]\n= novalue\n',
        'key = 1\n',
    ],
)
def test_fail_ini_file_that_does_not_parse(tmp_path, content):
    inifile = tmp_path / 'settings.ini'
    inifile.write_text(content)

    with pytest.raises(InvalidConfigurationFileError, match=r'settings\.ini'):
        return IniFile(inifile)['key']


@pytest.mark.parametrize('content', ['super-secret\n', '[settings]\n= super-secret\n'])
def test_ini_file_that_does_not_parse_is_not_in_the_traceback(tmp_path, content):
    inifile = tmp_path / 'settings.ini'
    inifile.write_text(content)

    with pytest.raises(InvalidConfigurationFileError) as error:
        IniFile(inifile)['key']

    assert 'super-secret' not in ''.join(traceback.format_exception(error.value))


@pytest.mark.parametrize('value', ['50%super-secret', '%(super-secret)s'])
@pytest.mark.parametrize('loader_class', [IniFile, RecursiveSearch])
def test_fail_invalid_percent_in_ini_file_without_leaking_the_value(tmp_path, loader_class, value):
    inifile = tmp_path / 'settings.ini'
    inifile.write_text(f'[settings]\npassword = {value}\nother = 1\n')
    path = {IniFile: inifile, RecursiveSearch: tmp_path}[loader_class]
    config = Configuration(loaders=[loader_class(path)])

    with pytest.raises(InvalidConfigurationFileError, match=r"'password' in .*settings\.ini") as error:
        config('password', default='fallback')

    assert 'super-secret' not in ''.join(traceback.format_exception(error.value))
    assert config('other') == '1'


def test_invalid_ini_file_does_not_fall_back_to_the_default(files_path):
    config = Configuration(loaders=[IniFile(files_path / 'invalid_section.ini')])

    with pytest.raises(MissingSettingsSectionError):
        config('DEBUG', default='on')


def test_default_var_format(inifile):
    config = IniFile(inifile)

    assert '_var' in config
    assert config['_var'] == 'test'


def test_custom_var_format(inifile):
    def formatter(x):
        return f'_{str.lower(x)}'

    config = IniFile(inifile, var_format=formatter)

    assert 'VAR' in config
    assert config['VAR'] == 'test'


def test_fail_missing_envfile_contains():
    config = IniFile('does-not-exist.ini')
    assert 'error' not in config


def test_fail_missing_envfile_get_item():
    config = IniFile('does-not-exist.ini')
    with pytest.raises(KeyError):
        return config['error']
