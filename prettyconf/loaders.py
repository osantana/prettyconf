import datetime
import time
from collections.abc import Callable
from configparser import InterpolationError
from pathlib import Path
from typing import TypeVar

try:
    import boto3
except ImportError:
    boto3 = None  # ty: ignore[invalid-assignment]

from .exceptions import InvalidConfigurationFileError, InvalidPathError, SourceNotFoundError
from .formats import AbstractFormat, EnvFormat, IniFormat, JsonFormat, KeyValueFormat
from .sources import NOT_SET as NOT_SET  # noqa: PLC0414 - re-exported, it has always been importable from here
from .sources import AbstractSource, CommandLineSource, EnvironmentSource, FileSource, ParameterStoreSource, get_args
from .sources import NotSet as NotSet  # noqa: PLC0414 - re-exported, it has always been importable from here

ContentT = TypeVar('ContentT')


class AbstractConfigurationLoader:
    def __repr__(self):
        raise NotImplementedError  # pragma: no cover

    def __contains__(self, item):
        raise NotImplementedError  # pragma: no cover

    def __getitem__(self, item):
        raise NotImplementedError  # pragma: no cover

    def check(self):
        return True


# noinspection PyAbstractClass
class AbstractConfigurationFileLoader(AbstractConfigurationLoader):
    file_filters = ()


class Loader(AbstractConfigurationLoader):
    def __init__(
        self,
        source: AbstractSource[ContentT],
        content_format: AbstractFormat[ContentT],
        var_format: Callable[[str], str] = str,
        *,
        ttl: datetime.timedelta = datetime.timedelta.max,
    ):
        self.source = source
        self.content_format = content_format
        self.var_format = var_format
        self.ttl = ttl
        self._values = None
        self._loaded_at = 0.0

    def __repr__(self):
        return f'{type(self).__name__}(source={self.source})'

    def _now(self):
        return time.monotonic()

    def _is_fresh(self):
        if self._values is None:
            return False

        return self._now() - self._loaded_at < self.ttl.total_seconds()

    def _load(self):
        if self._is_fresh():
            return self._values

        content = self.source.read()
        try:
            self._values = self.content_format.parse(content)
        except InvalidConfigurationFileError as ex:
            raise type(ex)(f'{ex} in {self.source}') from ex

        self._loaded_at = self._now()
        return self._values

    def check(self):
        try:
            self._load()
        except SourceNotFoundError:
            return False

        return super().check()

    def __contains__(self, item):
        if not self.check():
            return False

        return self.var_format(item) in self._load()

    def __getitem__(self, item):
        if not self.check():
            raise KeyError(f'{item!r}')

        name = self.var_format(item)
        try:
            return self._load()[name]
        except InterpolationError:
            raise InvalidConfigurationFileError(
                f"Invalid '%' in the value of {name!r} in {self.source}. Write '%%' for a literal '%'"
            ) from None


class SecretLoader(Loader):
    def __init__(
        self,
        source: AbstractSource[str],
        content_format: AbstractFormat[str] | None = None,
        var_format: Callable[[str], str] = str,
        *,
        ttl: datetime.timedelta = datetime.timedelta.max,
    ):
        super().__init__(source, content_format or JsonFormat(), var_format, ttl=ttl)


class CommandLine(Loader):
    """
    Extract configuration from an ``argparse`` parser.
    """

    # noinspection PyShadowingNames
    def __init__(self, parser, get_args=get_args):
        """
        :param parser: An `argparse` parser instance to extract variables from.
        :param function get_args: A function to extract args from the parser.
        :type parser: argparse.ArgumentParser
        """
        super().__init__(CommandLineSource(parser, get_args), KeyValueFormat())
        self.parser = parser
        self._load()

    def __repr__(self):
        return f'CommandLine(parser={self.parser})'


class IniFile(Loader, AbstractConfigurationFileLoader):
    file_extensions = ('*.ini', '*.cfg')

    def __init__(self, filename, section='settings', var_format=lambda x: x):
        """
        :param str filename: Path to the ``.ini/.cfg`` file.
        :param str section: Section name inside the config file.
        :param function var_format: A function to pre-format variable names.
        """
        super().__init__(FileSource(filename), IniFormat(section), var_format)
        self.filename = filename
        self.section = section

    def __repr__(self):
        return f'IniFile("{self.filename}")'


class Environment(Loader):
    """
    Get's configuration from the environment, by inspecting ``os.environ``.
    """

    def __init__(self, var_format=str.upper):
        """
        :param function var_format: A function to pre-format variable names.
        """
        super().__init__(EnvironmentSource(), KeyValueFormat(), var_format)

    def __repr__(self):
        return f'Environment(var_format={self.var_format})'


class EnvFile(Loader, AbstractConfigurationFileLoader):
    file_extensions = ('.env',)

    def __init__(self, filename='.env', var_format=str.upper):
        """
        :param str filename: Path to the ``.env`` file.
        :param function var_format: A function to pre-format variable names.
        """
        super().__init__(FileSource(filename), EnvFormat(), var_format)
        self.filename = filename

    def __repr__(self):
        return f'EnvFile("{self.filename}")'


class RecursiveSearch(AbstractConfigurationLoader):
    def __init__(self, starting_path=None, filetypes=(('.env', EnvFile), (('*.ini', '*.cfg'), IniFile)), root_path='/'):
        """
        :param str starting_path: The path to begin looking for configuration files.
        :param tuple filetypes: tuple of tuples with configuration loaders, order matters.
                                Defaults to
                                ``(('.env', EnvFile), (('*.ini', '*.cfg'), IniFile))``
        :param str root_path: Configuration lookup will stop at the given path. Defaults to
                              the root directory ``/``
        """
        self.root_path = str(Path(root_path).resolve())
        self._starting_path = self.root_path

        if starting_path:
            self.starting_path = starting_path

        self.filetypes = filetypes
        self._config_files = None

    @property
    def starting_path(self):
        return self._starting_path

    @starting_path.setter
    def starting_path(self, path):
        if not path:
            raise InvalidPathError('Invalid starting path')

        resolved_path = Path(path).resolve()
        if not resolved_path.is_relative_to(self.root_path):
            raise InvalidPathError('Invalid root path given')
        self._starting_path = str(resolved_path)

    @staticmethod
    def get_filenames(path, patterns):
        filenames = []
        if isinstance(patterns, str):
            patterns = (patterns,)

        for pattern in patterns:
            filenames += [str(filename) for filename in Path(path).glob(pattern)]
        return filenames

    def _scan_path(self, path):
        config_files = []

        for patterns, loader_class in self.filetypes:
            for filename in self.get_filenames(path, patterns):
                try:
                    loader = loader_class(filename=filename)
                    if not loader.check():
                        continue
                    config_files.append(loader)
                except InvalidConfigurationFileError:
                    continue

        return config_files

    def _discover(self):
        config_files = []

        path = Path(self.starting_path)
        root_path = Path(self.root_path)
        while True:
            if path.is_dir():
                config_files += self._scan_path(path)

            if path == root_path:
                break

            path = path.parent

        self._config_files = config_files

    @property
    def config_files(self):
        if self._config_files is None:
            self._discover()

        return self._config_files

    def __repr__(self):
        return f'RecursiveSearch(starting_path={self.starting_path})'

    def __contains__(self, item):
        return any(item in config_file for config_file in self.config_files)

    def __getitem__(self, item):
        for config_file in self.config_files:
            try:
                return config_file[item]
            except KeyError:
                continue
        raise KeyError(f'{item!r}')


class AwsParameterStore(Loader):
    def __init__(
        self,
        path='/',
        aws_access_key_id=None,
        aws_secret_access_key=None,
        region_name=None,
        endpoint_url=None,
    ):
        if not boto3:
            raise RuntimeError(
                'AwsParameterStore requires [aws] feature. Please install it: "pip install prettyconf[aws]"'
            )

        super().__init__(ParameterStoreSource(path, self._get_client), KeyValueFormat())
        self.path = path
        self.aws_access_key_id = aws_access_key_id
        self.aws_secret_access_key = aws_secret_access_key
        self.region_name = region_name
        self.endpoint_url = endpoint_url

    def _get_client(self):
        return boto3.client(
            service_name='ssm',
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
            region_name=self.region_name,
            endpoint_url=self.endpoint_url,
        )

    def __repr__(self):
        return f'AwsParameterStore(path={self.path} region={self.region_name})'
