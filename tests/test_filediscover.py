import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from prettyconf.exceptions import InvalidPathError
from prettyconf.loaders import EnvFile, RecursiveSearch


def test_config_file_parsing(create_file, files_path):
    create_file(files_path.parent / '.env')
    create_file(files_path.parent / 'setup.txt')  # invalid settings
    create_file(files_path.parent / 'settings.ini', '[settings]\nFOO=bar')
    discovery = RecursiveSearch(files_path.parent)

    assert repr(discovery).startswith('RecursiveSearch(starting_path=')
    assert len(discovery.config_files) == 2  # 2 *valid* files created

    assert 'FOO' in discovery
    assert discovery['FOO'] == 'bar'
    assert 'not_found' not in discovery


def test_should_not_look_for_parent_directory_when_it_finds_valid_configurations(files_path):
    starting_path = files_path / 'recursive' / 'valid'
    discovery = RecursiveSearch(starting_path, root_path=files_path)
    assert len(discovery.config_files) == 3

    filenames = [cfg.filename for cfg in discovery.config_files]
    assert str(starting_path / '.env') in filenames
    assert str(starting_path / 'settings.ini') in filenames


def test_should_look_for_parent_directory_when_it_finds_invalid_configurations(files_path):
    starting_path = files_path / 'recursive' / 'valid' / 'invalid'
    valid_path = files_path / 'recursive' / 'valid'
    discovery = RecursiveSearch(starting_path, root_path=files_path)
    assert len(discovery.config_files) == 3

    filenames = [cfg.filename for cfg in discovery.config_files]
    assert str(valid_path / '.env') in filenames
    assert str(valid_path / 'settings.ini') in filenames


def test_default_root_path_should_default_to_root_directory(files_path):
    discovery = RecursiveSearch(files_path.parent)
    assert discovery.root_path == '/'


def test_root_path_should_be_parent_of_starting_path():
    with pytest.raises(InvalidPathError):
        RecursiveSearch('/foo', root_path='/foo/bar/baz/')


def test_use_configuration_from_root_path_when_no_other_was_found(create_dir):
    root_dir, start_path = create_dir('start/here')

    test_file = (root_dir / 'settings.ini').resolve()
    with test_file.open('a') as file_:
        file_.write('[settings]')

    discovery = RecursiveSearch(start_path, root_path=root_dir)
    filenames = [cfg.filename for cfg in discovery.config_files]
    assert [str(test_file)] == filenames


def test_lookup_should_stop_at_root_path(create_dir):
    test_dir, start_path = create_dir('some/dirs/without/config')

    # create a file in the test_dir
    test_file = (test_dir / 'settings.ini').resolve()
    with test_file.open('a') as file_:
        file_.write('[settings]')

    root_dir = test_dir / 'some' / 'dirs'  # No settings here

    discovery = RecursiveSearch(start_path, root_path=root_dir)
    assert discovery.config_files == []


def test_config_file_fallback_loading(create_file, files_path):
    create_file(files_path.parent / '.env', 'SPAM=eggs')
    create_file(files_path.parent / 'settings.ini', '[settings]\nFOO=bar')
    discovery = RecursiveSearch(files_path.parent)

    assert discovery['FOO'] == 'bar'
    assert discovery['SPAM'] == 'eggs'


def test_config_file_fallback_loading_skipping_empty_settings(create_file, files_path):
    create_file(files_path.parent / '.env', 'SPAM=eggs\nFOO=bar')
    create_file(files_path.parent / 'settings.ini', '[no_settings_session]\nFOO=not_bar')

    discovery = RecursiveSearch(files_path.parent)

    assert discovery['FOO'] == 'bar'
    assert discovery['SPAM'] == 'eggs'


def test_discovery_skips_files_that_do_not_parse(tmp_path):
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'tox.ini').write_text('[tox]\nenvlist = py\nenvlist = pypy\n')
    (project / 'setup.cfg').write_text('[metadata]\nname = spam\n[metadata]\nversion = 1\n')
    (project / 'broken.cfg').write_text('[settings]\n= novalue\n')
    (project / 'flat.ini').write_text('key = 1\n')
    (project / '.env').write_bytes(b'\xff\xfe\x00binary')
    settings = (tmp_path / 'settings.ini').resolve()
    settings.write_text('[settings]\nFOO=bar')

    discovery = RecursiveSearch(project, root_path=tmp_path)

    assert discovery['FOO'] == 'bar'
    assert [config_file.filename for config_file in discovery.config_files] == [str(settings)]


def test_lookup_during_the_discovery_of_another_thread_finds_the_files(tmp_path):
    (tmp_path / '.env').write_text('SPAM=eggs\n')
    first_is_searching = threading.Event()
    both_are_searching = threading.Barrier(2, timeout=5)

    class WaitingEnvFile(EnvFile):
        def __init__(self, filename):
            super().__init__(filename)
            first_is_searching.set()
            both_are_searching.wait()

    discovery = RecursiveSearch(tmp_path, filetypes=(('.env', WaitingEnvFile),), root_path=tmp_path)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(discovery.__getitem__, 'SPAM')
        assert first_is_searching.wait(timeout=5)
        second = executor.submit(discovery.__getitem__, 'SPAM')

        assert second.result() == 'eggs'
        assert first.result() == 'eggs'


def test_env_dir_wont_break_loader(files_path):
    env_directory = files_path.parent / '.env'
    env_directory.mkdir(exist_ok=True)
    try:
        discovery = RecursiveSearch(files_path.parent)
    finally:
        env_directory.rmdir()

    assert 'FOO' not in discovery
