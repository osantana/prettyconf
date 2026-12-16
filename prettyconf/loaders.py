import warnings
from collections.abc import Callable
from configparser import InterpolationError
from pathlib import Path
from typing import TypeVar

try:
    import boto3
except ImportError:
    boto3 = None  # ty: ignore[invalid-assignment]

from .exceptions import InvalidConfigurationFileError, InvalidPathError, SourceNotFoundError
from .formats import AbstractFormat, EnvFormat, IniFormat, KeyValueFormat
from .sources import NOT_SET as NOT_SET  # noqa: PLC0414 - re-exported, it has always been importable from here
from .sources import AbstractSource, CommandLineSource, EnvironmentSource, FileSource, ParameterStoreSource, get_args
from .sources import NotSet as NotSet  # noqa: PLC0414 - re-exported, it has always been importable from here

ContentT = TypeVar('ContentT')

CONFIGS_REPLACEMENT = 'Read the values through the loader, and write a source to provide your own.'
PARSER_REPLACEMENT = 'Use content_format.parser instead.'
DEFAULT_REGION = 'us-east-1'
DEFAULT_REGION_WARNING = (
    f'AwsParameterStore without region_name uses {DEFAULT_REGION!r}. prettyconf 4.0 will leave the region to boto3, '
    'which reads AWS_DEFAULT_REGION and the AWS configuration files. Pass region_name to keep a fixed region, or '
    'region_name=None to leave it to boto3 now.'
)


def warn_deprecated_attribute(name, replacement):
    warnings.warn(
        f'{name} is deprecated and will be removed in prettyconf 4.0. {replacement}',
        DeprecationWarning,
        stacklevel=3,
    )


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
    ):
        self.source = source
        self.content_format = content_format
        self.var_format = var_format
        self._values = None

    def __repr__(self):
        return f'{type(self).__name__}(source={self.source})'

    def _load(self):
        if self._values is not None:
            return self._values

        content = self.source.read()
        try:
            self._values = self.content_format.parse(content)
        except InvalidConfigurationFileError as ex:
            raise type(ex)(f'{ex} in {self.source}') from ex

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
        self._configs = super()._load()

    def __repr__(self):
        return f'CommandLine(parser={self.parser})'

    @property
    def configs(self):
        warn_deprecated_attribute('CommandLine.configs', CONFIGS_REPLACEMENT)
        return self._configs

    @configs.setter
    def configs(self, values):
        warn_deprecated_attribute('CommandLine.configs', CONFIGS_REPLACEMENT)
        self._configs = values

    def _load(self):
        return self._configs


class IniFile(Loader, AbstractConfigurationFileLoader):
    file_extensions = ('*.ini', '*.cfg')

    def __init__(self, filename, section='settings', var_format=lambda x: x):
        """
        :param str filename: Path to the ``.ini/.cfg`` file.
        :param str section: Section name inside the config file.
        :param function var_format: A function to pre-format variable names.
        """
        self._ini_format = IniFormat(section)
        super().__init__(FileSource(filename), self._ini_format, var_format)
        self.filename = filename
        self.section = section

    def __repr__(self):
        return f'IniFile("{self.filename}")'

    @property
    def parser(self):
        warn_deprecated_attribute('IniFile.parser', PARSER_REPLACEMENT)
        return self._ini_format.parser

    @parser.setter
    def parser(self, parser):
        warn_deprecated_attribute('IniFile.parser', PARSER_REPLACEMENT)
        self._ini_format.parser = parser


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
        self._configs = {}

    def __repr__(self):
        return f'EnvFile("{self.filename}")'

    @property
    def configs(self):
        warn_deprecated_attribute('EnvFile.configs', CONFIGS_REPLACEMENT)
        return self._configs

    @configs.setter
    def configs(self, values):
        warn_deprecated_attribute('EnvFile.configs', CONFIGS_REPLACEMENT)
        self._configs = values

    def _load(self):
        if self._values is None:
            self._configs.update(super()._load())

        return self._configs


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
            except KeyError:  # noqa: PERF203 - the discovery chain is driven by the lookup failures
                continue
        raise KeyError(f'{item!r}')


class AwsParameterStore(Loader):
    def __init__(
        self,
        path='/',
        aws_access_key_id=None,
        aws_secret_access_key=None,
        region_name=NOT_SET,
        endpoint_url=None,
    ):
        if not boto3:
            raise RuntimeError(
                'AwsParameterStore requires [aws] feature. Please install it: "pip install prettyconf[aws]"'
            )

        if isinstance(region_name, NotSet):
            warnings.warn(DEFAULT_REGION_WARNING, DeprecationWarning, stacklevel=2)
            region_name = DEFAULT_REGION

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
