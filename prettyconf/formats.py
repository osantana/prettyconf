import copy
import io
import json
import tomllib
from collections.abc import Mapping
from configparser import ConfigParser
from configparser import Error as ConfigParserError
from typing import Any

from .exceptions import InvalidConfigurationFileError, MissingSettingsSectionError
from .parsers import EnvFileParser


class AbstractFormat[ContentT]:
    def parse(self, content: ContentT) -> Mapping[str, Any]:
        raise NotImplementedError  # pragma: no cover


class KeyValueFormat(AbstractFormat[Mapping[str, Any]]):
    def parse(self, content: Mapping[str, Any]) -> Mapping[str, Any]:
        return content


class EnvFormat(AbstractFormat[str]):
    def parse(self, content: str) -> Mapping[str, Any]:
        values = {}
        values.update(EnvFileParser(io.StringIO(content)).parse_config())
        return values


class JsonFormat(AbstractFormat[str]):
    def parse(self, content: str) -> Mapping[str, Any]:
        try:
            values = json.loads(content)
        except json.JSONDecodeError as ex:
            raise InvalidConfigurationFileError('Invalid JSON content') from ex

        if not isinstance(values, dict):
            raise InvalidConfigurationFileError('JSON content is not an object')

        return values


class TomlFormat(AbstractFormat[str]):
    def __init__(self, table=''):
        self.table = table

    def parse(self, content: str) -> Mapping[str, Any]:
        try:
            values = tomllib.loads(content)
        except tomllib.TOMLDecodeError as ex:
            raise InvalidConfigurationFileError('Invalid TOML content') from ex

        names = [name for name in self.table.split('.') if name]
        for name in names:
            values = values.get(name)
            if not isinstance(values, dict):
                raise MissingSettingsSectionError(f'Missing [{self.table}] table')

        return values


class IniFormat(AbstractFormat[str]):
    def __init__(self, section='settings'):
        self.section = section
        self.parser = ConfigParser(allow_no_value=True)
        self._unread_parser = None

    def _renew_parser(self):
        if self._unread_parser is None:
            self._unread_parser = copy.deepcopy(self.parser)
            return self.parser

        self.parser = copy.deepcopy(self._unread_parser)
        return self.parser

    def parse(self, content: str) -> Mapping[str, Any]:
        parser = self._renew_parser()
        try:
            parser.read_string(content)
        except ConfigParserError:
            raise InvalidConfigurationFileError('Invalid INI content') from None

        if not parser.has_section(self.section):
            raise MissingSettingsSectionError(f'Missing [{self.section}] section')

        return parser[self.section]
