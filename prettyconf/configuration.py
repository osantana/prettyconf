import copy
import pathlib
import sys
from collections.abc import Callable, Mapping
from typing import Any, TypeVar, overload

from .casts import (
    JSON,
    URL,
    AbstractCast,
    Base64,
    Boolean,
    Decimal,
    Enum,
    Eval,
    Float,
    Integer,
    List,
    MemberT,
    Option,
    Path,
    Timedelta,
    Tuple,
    require_cast,
)
from .collector import collected_errors
from .exceptions import InvalidConfigurationError, UnknownConfigurationError
from .loaders import Environment, RecursiveSearch
from .wrappers import SecretValue

MAGIC_FRAME_DEPTH = 2

T = TypeVar('T')
D = TypeVar('D')
W = TypeVar('W')


class _NotGiven:
    def __repr__(self):
        return '<not given>'


_NOT_GIVEN = _NotGiven()


def _unchanged(value):
    return value


def _caller_path():
    # MAGIC! Get the caller's module path.
    frame = sys._getframe(MAGIC_FRAME_DEPTH)  # noqa: SLF001
    return str(pathlib.Path(frame.f_code.co_filename).resolve().parent)


class Configuration:
    # Shortcut for standard casts
    boolean = Boolean()
    int = Integer()
    float = Float()
    decimal = Decimal()
    path = Path()
    timedelta = Timedelta()
    url = URL()
    list = List()
    tuple = Tuple()
    eval = Eval()
    json = JSON()
    base64 = Base64()  # Base64('utf-8') decodes to str instead

    # Shortcut for standard wrappers
    secret = SecretValue

    @staticmethod
    def option(options: Mapping[str, T]) -> Option[T]:
        return Option(options)

    @staticmethod
    def enum(members: type[MemberT]) -> Enum[MemberT]:
        return Enum(members)

    def __init__(self, loaders=None):
        self.prefix = ''
        self._recursive_search = None
        if loaders is None:
            self._recursive_search = RecursiveSearch()
            loaders = [
                Environment(),
                self._recursive_search,
            ]

        self.loaders = loaders

    def __repr__(self):
        loaders = ', '.join([repr(loader) for loader in self.loaders])
        return f'{self.__class__.__name__}(loaders=[{loaders}])'

    def __getitem__(self, prefix: str) -> 'Configuration':
        namespace = copy.copy(self)
        namespace.prefix = self.prefix + prefix
        return namespace

    @overload
    def __call__(self, item: str) -> str: ...

    @overload
    def __call__(self, item: str, *, default: D) -> str | D: ...

    @overload
    def __call__(self, item: str, cast: AbstractCast[T], *, default: Any = ...) -> T: ...

    @overload
    def __call__(self, item: str, *, wrapper: type[SecretValue[Any]]) -> SecretValue[str]: ...

    @overload
    def __call__(self, item: str, *, default: D, wrapper: type[SecretValue[Any]]) -> SecretValue[str | D]: ...

    @overload
    def __call__(
        self, item: str, cast: AbstractCast[T], *, default: Any = ..., wrapper: type[SecretValue[Any]]
    ) -> SecretValue[T]: ...

    @overload
    def __call__(
        self, item: str, cast: AbstractCast[Any] = ..., *, default: Any = ..., wrapper: Callable[..., W]
    ) -> W: ...

    def __call__(self, item, cast=_unchanged, *, default=_NOT_GIVEN, wrapper=_unchanged):
        if cast is not _unchanged:
            require_cast(cast)

        if not callable(wrapper):
            raise TypeError('Wrapper must be callable')

        item = self.prefix + item

        if self._recursive_search:
            self._recursive_search.starting_path = _caller_path()

        try:
            return self._lookup(item, cast, default, wrapper)
        except (InvalidConfigurationError, UnknownConfigurationError) as ex:
            errors = collected_errors.get()
            if errors is None:
                raise

            errors.append(ex.with_traceback(None))
            return None

    def _lookup(self, item, cast, default, wrapper):
        for loader in self.loaders:
            try:
                value = loader[item]
            except KeyError:
                continue

            return wrapper(self._cast(item, cast, value))

        if default is _NOT_GIVEN:
            raise UnknownConfigurationError(f"Configuration '{item}' not found")

        return wrapper(self._cast(item, cast, default))

    @staticmethod
    def _cast(item, cast, value):
        try:
            return cast(value)
        except InvalidConfigurationError as ex:
            raise InvalidConfigurationError(f"Configuration '{item}' is invalid: {ex}") from ex
