import ast
import base64
import binascii
import datetime
import decimal
import enum
import json
import pathlib
import re
import urllib.parse
from collections.abc import Callable, Mapping
from typing import Any, ClassVar, Generic, TypeVar, overload

from .exceptions import InvalidConfigurationError

T = TypeVar('T')
U = TypeVar('U')
ContentT = TypeVar('ContentT', bytes, str)
MemberT = TypeVar('MemberT', bound=enum.Enum)


class AbstractCast(Generic[T]):
    def __call__(self, value) -> T:
        raise NotImplementedError  # pragma: no cover


def require_cast(cast):
    if isinstance(cast, AbstractCast):
        return

    raise TypeError(
        f'{cast!r} is not a cast. Use one of the config.* casts or an instance of a prettyconf.casts.AbstractCast '
        'subclass.'
    )


class BoundedCast(AbstractCast[T]):
    def __init__(self, minimum=None, maximum=None):
        self.minimum = minimum
        self.maximum = maximum

    def _check(self, value):
        if self.minimum is not None and not value >= self.minimum:
            raise InvalidConfigurationError(f'Value must be at least {self.minimum}')

        if self.maximum is not None and not value <= self.maximum:
            raise InvalidConfigurationError(f'Value must be at most {self.maximum}')

        return value


class Integer(BoundedCast[int]):
    def __call__(self, value) -> int:
        try:
            return self._check(int(value))
        except (TypeError, ValueError) as ex:
            raise InvalidConfigurationError('Value is not a valid integer') from ex


class Float(BoundedCast[float]):
    def __call__(self, value) -> float:
        try:
            return self._check(float(value))
        except (TypeError, ValueError) as ex:
            raise InvalidConfigurationError('Value is not a valid float') from ex


class Decimal(BoundedCast[decimal.Decimal]):
    def __call__(self, value) -> decimal.Decimal:
        try:
            return self._check(decimal.Decimal(value))
        except (decimal.InvalidOperation, TypeError, ValueError) as ex:
            raise InvalidConfigurationError('Value is not a valid decimal') from ex


class Path(AbstractCast[pathlib.Path]):
    def __call__(self, value) -> pathlib.Path:
        try:
            return pathlib.Path(value)
        except TypeError as ex:
            raise InvalidConfigurationError('Value is not a valid path') from ex


class Timedelta(BoundedCast[datetime.timedelta]):
    units: ClassVar[dict[str, str]] = {
        'ms': 'milliseconds',
        's': 'seconds',
        'm': 'minutes',
        'h': 'hours',
        'd': 'days',
    }
    number = r'\d+(?:\.\d+)?'
    seconds_pattern = re.compile(number)
    parts_pattern = re.compile(rf'({number})(ms|s|m|h|d)')
    duration_pattern = re.compile(rf'(?:{number}(?:ms|s|m|h|d))+')

    def _parse(self, text) -> datetime.timedelta:
        if self.seconds_pattern.fullmatch(text):
            return datetime.timedelta(seconds=float(text))

        if not self.duration_pattern.fullmatch(text):
            raise ValueError(text)

        duration = datetime.timedelta()
        for amount, unit in self.parts_pattern.findall(text):
            duration += datetime.timedelta(**{self.units[unit]: float(amount)})

        return duration

    def __call__(self, value) -> datetime.timedelta:
        if isinstance(value, datetime.timedelta):
            return self._check(value)

        try:
            return self._check(self._parse(str(value).strip()))
        except (ValueError, OverflowError) as ex:
            raise InvalidConfigurationError('Value is not a valid duration') from ex


class URL(AbstractCast[urllib.parse.SplitResult]):
    def __call__(self, value) -> urllib.parse.SplitResult:
        if not isinstance(value, str):
            raise InvalidConfigurationError('Value is not a valid URL')

        try:
            url = urllib.parse.urlsplit(value)
            url.port  # noqa: B018 - reading the port is what validates it
        except ValueError as ex:
            raise InvalidConfigurationError('Value is not a valid URL') from ex

        separator = value[len(url.scheme) : len(url.scheme) + 3]
        if not url.scheme or separator != '://':
            raise InvalidConfigurationError('Value is not a valid URL: it needs a scheme followed by ://')

        if not url.netloc and not url.path:
            raise InvalidConfigurationError('Value is not a valid URL: nothing follows the scheme')

        return url


class Enum(AbstractCast[MemberT]):
    def __init__(self, members: type[MemberT]):
        self.members = members

    def __call__(self, value) -> MemberT:
        try:
            return self.members[value]
        except (KeyError, TypeError):
            pass

        try:
            return self.members(value)
        except ValueError as ex:
            choices = ', '.join(member.name for member in self.members)
            raise InvalidConfigurationError(f'Value is not one of the valid options: {choices}') from ex


class Eval(AbstractCast[Any]):
    def __call__(self, value) -> Any:
        try:
            return ast.literal_eval(value)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError) as ex:
            raise InvalidConfigurationError('Value is not a valid Python literal') from ex


class Boolean(AbstractCast[bool]):
    default_values: ClassVar[dict[str, bool]] = {
        '1': True,
        'true': True,
        'yes': True,
        'y': True,
        'on': True,
        't': True,
        '0': False,
        'false': False,
        'no': False,
        'n': False,
        'off': False,
        'f': False,
    }

    def __init__(self, values=None):
        self.values = dict(self.default_values)
        self.values.update(values or {})

    def __call__(self, value) -> bool:
        try:
            return self.values[str(value).lower()]
        except KeyError as ex:
            raise InvalidConfigurationError('Value is not a valid boolean') from ex


class DelimitedSequence(AbstractCast[T]):
    def __init__(self, delimiter=',', quotes='"\''):
        self.delimiter = delimiter
        self.quotes = quotes
        self.cast: Callable[..., Any] = str

    def _parse(self, value) -> list[Any]:
        if isinstance(value, (list, tuple)):
            return [self.cast(element) for element in value]

        if not isinstance(value, str):
            raise InvalidConfigurationError('Value is not a valid sequence')

        return [self.cast(element.strip()) for element in self._split(value)]

    def _split(self, string) -> list[str]:
        elements = []
        element = []
        quote = ''
        for char in string:
            # open quote
            if char in self.quotes and not quote:
                quote = char
                element.append(char)
                continue

            # close quote
            if char in self.quotes and char == quote:
                quote = ''
                element.append(char)
                continue

            if quote:
                element.append(char)
                continue

            if char == self.delimiter:
                elements.append(''.join(element))
                element = []
                continue

            element.append(char)

        # remaining element
        if element:
            elements.append(''.join(element))

        return elements


class ListOf(DelimitedSequence[list[U]]):
    def __init__(self, cast: AbstractCast[U], delimiter=',', quotes='"\''):
        super().__init__(delimiter, quotes)
        self.cast = cast

    def __call__(self, value) -> list[U]:
        return list(self._parse(value))


class List(DelimitedSequence[list[str]]):
    def __getitem__(self, cast: AbstractCast[U]) -> ListOf[U]:
        require_cast(cast)
        return ListOf(cast, self.delimiter, self.quotes)

    def __call__(self, value) -> list[str]:
        return list(self._parse(value))


class TupleOf(DelimitedSequence[tuple[U, ...]]):
    def __init__(self, cast: AbstractCast[U], delimiter=',', quotes='"\''):
        super().__init__(delimiter, quotes)
        self.cast = cast

    def __call__(self, value) -> tuple[U, ...]:
        return tuple(self._parse(value))


class Tuple(DelimitedSequence[tuple[str, ...]]):
    def __getitem__(self, cast: AbstractCast[U]) -> TupleOf[U]:
        require_cast(cast)
        return TupleOf(cast, self.delimiter, self.quotes)

    def __call__(self, value) -> tuple[str, ...]:
        return tuple(self._parse(value))


class Option(AbstractCast[T]):
    """
    Example::
        _INSTALLED_APPS = ("foo", "bar")
        INSTALLED_APPS = config("ENVIRONMENT", default="production", cast=Option({
            "production": _INSTALLED_APPS,
            "local": _INSTALLED_APPS + ("baz",)
        }))
    """

    def __init__(self, options: Mapping[str, T]):
        self.options = options

    def __call__(self, value) -> T:
        try:
            return self.options[value]
        except KeyError as ex:
            choices = ', '.join(repr(option) for option in self.options)
            raise InvalidConfigurationError(f'Value is not one of the valid options: {choices}') from ex


class JSON(AbstractCast[Any]):
    @overload
    def __getitem__(self, kind: type[dict]) -> 'JSONOf[dict[str, Any]]': ...

    @overload
    def __getitem__(self, kind: type[list]) -> 'JSONOf[list[Any]]': ...

    def __getitem__(self, kind):
        if kind is dict or kind is list:
            return JSONOf(kind)

        raise TypeError(f'{kind!r} is not dict or list, the kinds of JSON document config.json can check.')

    def __call__(self, value) -> Any:
        try:
            return json.loads(value)
        except json.JSONDecodeError as ex:
            raise InvalidConfigurationError('Value is not valid JSON') from ex
        except TypeError:
            return value


class JSONOf(AbstractCast[T]):
    def __init__(self, kind: type):
        self.kind = kind
        self.document = JSON()

    def __repr__(self):
        return f'JSONOf(kind={self.kind.__name__})'

    def __call__(self, value) -> T:
        document = self.document(value)
        if not isinstance(document, self.kind):
            raise InvalidConfigurationError(f'JSON document is not a {self.kind.__name__}')

        return document


class Base64(AbstractCast[ContentT]):
    @overload
    def __init__(self: 'Base64[bytes]', encoding: None = None) -> None: ...

    @overload
    def __init__(self: 'Base64[str]', encoding: str) -> None: ...

    def __init__(self, encoding=None):
        self.encoding = encoding

    def __repr__(self):
        return f'Base64(encoding={self.encoding!r})'

    def __getitem__(self, cast: AbstractCast[U]) -> 'Base64Of[U]':
        require_cast(cast)
        return Base64Of(cast, self.encoding or 'utf-8')

    @staticmethod
    def _join_lines(value):
        if isinstance(value, str):
            value = value.encode('ascii')

        return b''.join(value.split())

    def _decode(self, value) -> Any:
        try:
            data = self._join_lines(value)
            content = base64.b64decode(data, validate=True)
        except (binascii.Error, TypeError, AttributeError, UnicodeEncodeError) as ex:
            raise InvalidConfigurationError('Value is not a valid base64 encoded file') from ex

        if base64.b64encode(content) != data:
            raise InvalidConfigurationError('Value is not canonically encoded base64')

        if self.encoding is None:
            return content

        try:
            return content.decode(self.encoding)
        except (UnicodeDecodeError, LookupError) as ex:
            raise InvalidConfigurationError(f'Base64 encoded file is not valid {self.encoding}') from ex

    def __call__(self, value) -> ContentT:
        return self._decode(value)


class Base64Of(AbstractCast[U]):
    def __init__(self, cast: AbstractCast[U], encoding: str = 'utf-8'):
        self.cast = cast
        self.text = Base64(encoding)

    def __repr__(self):
        return f'Base64Of(cast={self.cast!r}, encoding={self.text.encoding!r})'

    def __call__(self, value) -> U:
        return self.cast(self.text(value))
