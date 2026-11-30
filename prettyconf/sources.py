import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Generic, TypeVar

from .exceptions import InvalidConfigurationFileError, SourceNotFoundError

ContentT = TypeVar('ContentT')


class NotSet(str):
    """
    A special type that behaves as a replacement for None.
    We have to put a new default value to know if a variable has been set by
    the user explicitly. This is useful for the ``CommandLine`` loader, when
    CLI parsers force you to set a default value, and thus, break the discovery
    chain.
    """

    __slots__ = ()


NOT_SET = NotSet()


def get_args(parser):
    """
    Converts arguments extracted from a parser to a dict,
    and will dismiss arguments which default to NOT_SET.

    :param parser: an ``argparse.ArgumentParser`` instance.
    :type parser: argparse.ArgumentParser
    :return: Dictionary with the configs found in the parsed CLI arguments.
    :rtype: dict
    """
    args = vars(parser.parse_args()).items()
    return {key: val for key, val in args if not isinstance(val, NotSet)}


class AbstractSource(Generic[ContentT]):
    def __str__(self):
        return type(self).__name__

    def read(self) -> ContentT:
        raise NotImplementedError  # pragma: no cover


class EnvironmentSource(AbstractSource[Mapping[str, Any]]):
    def read(self) -> Mapping[str, Any]:
        return os.environ


class FileSource(AbstractSource[str]):
    def __init__(self, path):
        self.path = Path(path)

    def __str__(self):
        return str(self.path)

    def read(self) -> str:
        if not self.path.is_file():
            raise SourceNotFoundError(f'File {self.path} not found')

        try:
            return self.path.read_text()
        except FileNotFoundError as ex:
            raise SourceNotFoundError(f'File {self.path} not found') from ex
        except UnicodeDecodeError as ex:
            raise InvalidConfigurationFileError(f'Invalid configuration file {self.path}') from ex


class CommandLineSource(AbstractSource[Mapping[str, Any]]):
    # noinspection PyShadowingNames
    def __init__(self, parser, get_args=get_args):
        self.parser = parser
        self.get_args = get_args

    def read(self) -> Mapping[str, Any]:
        return self.get_args(self.parser)


class ParameterStoreSource(AbstractSource[Mapping[str, Any]]):
    def __init__(self, path, get_client):
        self.path = path
        self.get_client = get_client

    def read(self) -> Mapping[str, Any]:
        client = self.get_client()
        parameters = {}
        arguments = {'Path': self.path}

        while True:
            response = client.get_parameters_by_path(**arguments)
            for parameter in response['Parameters']:
                parameters[parameter['Name'].split('/')[-1]] = parameter['Value']

            next_token = response.get('NextToken')
            if not next_token:
                return parameters

            arguments['NextToken'] = next_token
