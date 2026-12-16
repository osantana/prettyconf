# Changelog

## 4.0.1

### Fixes

- Keep rejected values out of the traceback. The error message never had
  the value, but the original exception, printed above it, did. For a
  setting `"hunter2"` read with `config.int`, the log showed `invalid
  literal for int() with base 10: 'hunter2'`. It also happened with other
  casts and with a `.ini` file that does not parse.
- Fix a setting reported as missing, or replaced by its `default`, when
  two threads made the first lookups at the same time. One of them did
  not wait for the other to finish searching for the files.
- Ignore the quotes in a `.env` comment. `KEY=v  # it's a "test"` used to
  add two quotes to the value.
- Keep the spaces at the end of a quoted value in a `.env` file.
  `KEY="abc "` used to lose the space.
- Raise `InvalidConfigurationFileError` for a value with an invalid `%`
  in a `.ini` file, such as `password = 50%off`. The exception used to
  come from `configparser` and it showed part of the value. Write `%%`
  when you need a percent sign.
- Stop returning a setting that was removed from a `.ini` source, when
  the loader has a `ttl` and reads the source again.

## 4.0.0

### Upgrading

- Install the last 3.x release first, with `pip install "prettyconf<4"`,
  and run your settings and your tests with
  `python -W error::DeprecationWarning`. What this release removes or
  changes emits a `DeprecationWarning` there, apart from the end of
  support for Python 3.10, 3.11 and 3.12. Fix what is reported, then
  install 4.0 on Python 3.13 or newer.

### Backward incompatible changes

- Drop support for Python 3.10, 3.11 and 3.12. The minimum supported
  version is now 3.13. On an older Python, `pip` and `uv` keep
  installing the last 3.x release.
- A cast has to be an `AbstractCast` instance. `cast=int`, `cast=bool`,
  a plain function or a lambda raise `TypeError`, after emitting a
  `DeprecationWarning` since 3.1.0. Use the `config.*` casts, or inherit
  from `AbstractCast` to write your own. The same goes for the cast between
  brackets in `config.list[...]`, `config.tuple[...]` and
  `config.base64[...]`. Type checkers now report these calls too.
- Remove the exception names deprecated in 3.0.0:
  `ConfigurationException`, `InvalidConfiguration`, `InvalidPath`,
  `UnknownConfiguration`, `InvalidConfigurationFile` and
  `MissingSettingsSection`. Use the names with the `Error` suffix.
- Remove `IniFile.parser`, `EnvFile.configs` and `CommandLine.configs`,
  deprecated in 3.2.0. Use `content_format.parser` to reach the
  `ConfigParser` of an `IniFile`. Read the values of a loader through the
  loader, and write a source to give a loader values of your own.
- `AwsParameterStore` without `region_name` leaves the region to
  `boto3`, which reads `AWS_DEFAULT_REGION` and the AWS configuration
  files. It used `us-east-1` whatever they said, and emitted a
  `DeprecationWarning` since 3.3.0. Pass `region_name='us-east-1'` to
  keep reading from that region.

### Other changes

- 4.0 is the last release that breaks compatibility. The new Compatibility
  page of the docs says what that covers: what is public, that a deprecated
  name is no longer removed, and that from now on support for a Python
  version ends in a minor release after its end of life.
- Add `DirectorySource`, which reads a directory with one file per
  setting, the way Docker and Kubernetes mount secrets:
  `Loader(DirectorySource("/run/secrets"), KeyValueFormat())`. Each file is
  read when its setting is asked for, so a rotated secret is seen on the
  next lookup.
- Add `TomlFormat`, which reads a TOML document or one table of it:
  `Loader(FileSource("pyproject.toml"), TomlFormat("tool.myapp"))`.
- `Loader` takes a `ttl`, as a keyword argument. After that time the next
  lookup reads the source again, for sources whose values change while the
  application runs.
- `config.json` takes `dict` or `list` between brackets.
  `config.json[dict]` raises `InvalidConfigurationError` when the document
  is anything but a JSON object, and type checkers see `dict[str, Any]`
  where `config.json` alone gives `Any`. Only the outside of the document
  is checked.

## 3.3.1

- Fix `config.list` and `config.tuple` receiving a value that already is
  a list or a tuple, as a `default` or from a `JsonFormat` source. The
  elements were glued into one, so `default=["a", "b"]` came back as
  `["ab"]`, and a list of numbers raised `TypeError`. Each element now
  goes through the element cast.
- Fix `config.list` and `config.tuple` given a value that is neither text
  nor a sequence, such as `default=None`. They raised a `TypeError` that
  did not name the setting, or returned the keys of a `dict` glued into one
  element. They now raise `InvalidConfigurationError`, as the other casts
  do.
- Fix `Boolean(values)` ignoring values that were not a `dict`. A
  mapping of another type or a list of pairs was dropped without a word, and
  the cast kept only the default values. It now takes anything a `dict` is
  built from, and Python raises `TypeError` or `ValueError` for what is
  not.

## 3.3.0

### Deprecations

- `AwsParameterStore` emits a `DeprecationWarning` when `region_name`
  is left out. It uses `us-east-1` then, whatever `AWS_DEFAULT_REGION`
  and the AWS configuration files say. In 4.0 the region is left to
  `boto3`, which reads both. Pass `region_name` to keep a fixed region,
  or `region_name=None` to leave it to `boto3` already.

## 3.2.0

### Deprecations

- `IniFile.parser`, `EnvFile.configs` and `CommandLine.configs` emit a
  `DeprecationWarning` when read or assigned, and will be removed in 4.0.
  They exposed what the loaders keep inside, and 3.1.0 only kept them to
  stay compatible. Use `content_format.parser` to reach the
  `ConfigParser` of an `IniFile`. Read the values of a loader through the
  loader, and write a source to give a loader values of your own.

## 3.1.0

### Backward incompatible changes

- A loader no longer hides the reason it could not load. `IniFile` raises
  `InvalidConfigurationFileError` for a file that does not parse and
  `MissingSettingsSectionError` for a file without the `[settings]`
  section, and `AwsParameterStore` lets the `boto3` error through when
  the parameter store cannot be reached. Both used to be skipped in silence:
  with wrong AWS credentials or a typo in an `.ini` file the application
  started with the `default` of every setting. A file that does not exist
  is still skipped. If the same code runs where there is no access to AWS,
  leave `AwsParameterStore` out of `config.loaders` there.
- `config.eval` raises `InvalidConfigurationError` for an invalid value,
  where it used to raise the `ValueError` or `SyntaxError` of
  `ast.literal_eval`. Code that caught those needs to catch
  `InvalidConfigurationError` instead.

### Other changes

- Add a `wrapper` argument to `config()`. It is called with the value the
  cast returned: `config("PIN", cast=config.int, wrapper=config.secret)`.
- Add the `config.secret` wrapper. It returns a `SecretValue`, which prints
  as `***` and gives the value back through `reveal()`. A `SecretValue`
  is not a string: `json.dumps` and concatenation raise `TypeError`. Type
  checkers keep the type of the value, so the example above is a
  `SecretValue[int]`.
- Add the `config.int` and `config.float` casts. Unlike `cast=int`, they
  raise `InvalidConfigurationError` naming the variable, and never put the
  rejected value in the message.
- Add the `config.decimal` and `config.path` casts, for `decimal.Decimal`
  and `pathlib.Path`.
- Add the `config.timedelta` cast, which reads a duration into a
  `datetime.timedelta`: a number of seconds, or numbers with the units
  `ms`, `s`, `m`, `h` and `d`, as in `500ms` or `1h30m`.
- Add the `config.url` cast, which returns the result of
  `urllib.parse.urlsplit` after checking that the value has a scheme
  followed by `://` and a valid port.
- `Integer`, `Float`, `Decimal` and `Timedelta` take a `minimum`
  and a `maximum`: `cast=Integer(minimum=1, maximum=65535)`. A value
  outside the limits raises `InvalidConfigurationError` naming the limit.
- Add the `config.enum` cast: `config.enum(LogLevel)` accepts the name or
  the value of a member and returns the member. An invalid value is reported
  with the list of valid names.
- `config.list` and `config.tuple` take an element cast:
  `config.list[config.int]` returns a `list[int]`, for the type checker
  and at runtime.
- `config.base64` takes the cast of its content the same way:
  `config.base64[config.json]` decodes the value and reads the result as
  JSON. The content reaches the other cast as UTF-8 text, or in the encoding
  given to `Base64`.
- The casts page describes the builtin casts by what they do: return a type,
  read a format, or undo an encoding.
- `config.eval` is now a cast object like the others, instead of a bare
  function, and its error message no longer carries the value.
- Add namespaces: `config["AUTH0_"]` returns a configuration that adds the
  prefix to every name, so `config["AUTH0_"]("TOKEN")` reads
  `AUTH0_TOKEN`. Namespaces can be nested and take the same arguments as
  `config`.
- Split the loaders into sources and formats. A source knows where the
  configuration lives (`EnvironmentSource`, `FileSource`,
  `CommandLineSource`, `ParameterStoreSource`), a format turns its
  content into names and values (`KeyValueFormat`, `EnvFormat`,
  `IniFormat`, `JsonFormat`), and `Loader` joins one of each:
  `Loader(FileSource("secrets.json"), JsonFormat())`. Reading from a vault
  or a new file format now takes one small class instead of a whole loader.
  The existing loaders are built this way and keep their arguments,
  attributes and behaviour.
- `IniFile` and `RecursiveSearch` skip a directory whose name ends in
  `.ini` or `.cfg`, as `EnvFile` already did, instead of raising
  `IsADirectoryError`.
- `RecursiveSearch` skips every file that does not parse. A `tox.ini` or
  `setup.cfg` with a duplicated option, or a `.env` that is not text,
  used to stop `config()` with an error of `configparser` or a
  `UnicodeDecodeError`.
- `AbstractCast` is generic on the type the cast returns:
  `class Percentage(AbstractCast[float])`. PyCharm now infers the type of
  `config.base64`, `Base64("utf-8")` and `config.option(...)`, which it
  reported as an unsolved type variable since 3.0.0.
- Add support for Python 3.15.
- Compare prettyconf to pydantic-settings in the FAQ.
- Update the action that publishes to PyPI to 1.14.3 and `urllib3` in the
  lock file to 2.8.0, closing three security alerts. Neither is part of what
  `pip install prettyconf` brings: the first runs in the release workflow
  and the second is only pinned in the lock file used for development.

### Deprecations

- Passing anything that is not an `AbstractCast` instance as a cast emits a
  `DeprecationWarning`, and will stop working in the next major release.
  That covers the native types (`cast=int`, `cast=bool`, `cast=list`),
  plain functions and lambdas. The native types were never reliable casts:
  `bool("false")` is `True` and `list("a,b")` splits the string into
  characters. Use the `config.*` casts, or inherit from `AbstractCast` to
  write your own.

## 3.0.1

- Fix the `base64` cast accepting malformed padding depending on the
  interpreter. CPython only rejects it consistently from 3.12.10 on, so
  `YWJj===` decoded fine on some versions and raised on others, including
  between patch releases of 3.12. The cast now requires the value to be the
  canonical encoding of what it decodes to, which behaves the same
  everywhere and also rejects non-canonical trailing bits.
- Add a `make test-all` target, which runs the test suite against every
  supported python version, and a `make check-versions` check that fails
  when the CI matrix drifts from the classifiers in `pyproject.toml`.
- Fix the release workflow passing an empty python version to `setup-uv`,
  and declaring job permissions that dropped the `contents: read` needed by
  the checkout step.

## 3.0.0

### Backward incompatible changes

- Rewrite the `.env` parser to follow shell/bash rules. A `#` now only
  starts a comment at the beginning of a line or after whitespace, so
  `PASSWORD=abc#123` reads as `abc#123` instead of `abc`. A backslash
  now escapes the next character and is dropped from the value, so
  `VALUE=a\#b` reads as `a#b` instead of `a`. Quoting state no longer
  leaks from one variable into the next. **This changes values silently**:
  review any `.env` entry containing `#` or `\` before upgrading.
- Drop support for Python 3.9. The minimum supported version is now 3.10.
- `default` is now an explicit keyword-only argument instead of being read
  from `**kwargs`. Passing an unexpected keyword argument raises
  `TypeError` instead of being silently ignored.
- `config.option` is now a factory function rather than the `Option` class
  itself, so the option type survives the attribute access.
- `Tuple` is no longer a subclass of `List`; both now derive from
  `DelimitedSequence`, and the undocumented `List.cast()` hook is gone.
- Casts no longer put the value they rejected in their error message, which
  leaked secrets into tracebacks and logs. The message now names the
  configuration that failed and why, and `Option` lists the valid choices
  instead of the rejected value.
- A `KeyError` raised by a cast is no longer mistaken for "this loader does
  not have the variable". Only a `KeyError` from a loader moves the lookup
  down the chain, as the documentation always described.

### Deprecations

- Every exception was renamed to carry the `Error` suffix
  (`ConfigurationError`, `InvalidConfigurationError`, `InvalidPathError`,
  `UnknownConfigurationError`, `InvalidConfigurationFileError` and
  `MissingSettingsSectionError`). The old names are aliases of the new ones,
  so existing `except` clauses keep working; importing them now emits a
  `DeprecationWarning` and they will be removed in a future release.

### Other changes

- `config()` now infers its return type from the `cast` argument, so
  `config("DEBUG", cast=config.boolean)` is typed as `bool` and
  `config("PORT", cast=int)` as `int`. The package ships a `py.typed`
  marker, so the annotations reach the type checkers of anyone installing it
- Add a `config.base64` cast, which decodes a whole file encoded as a single
  base64 string, so credentials that only exist as files (a `.json` service
  account, a `.p8` signing key) fit in one configuration variable. It
  returns `bytes`, or `str` when built as `Base64("utf-8")`
- Add support for Python 3.14
- Fix `Boolean(values)` mutating the class-wide `default_values`
  dictionary, which leaked custom values into every other instance
- Document the exception hierarchy, which was not documented at all
- Document the `.env` file syntax: comments, quoting, escaping and line
  continuation, including what changed in this release
- Mention FastAPI alongside Django and Flask in the documentation and in the
  package classifiers, and fix the package keywords, which described a
  different project entirely
- Fix the Read the Docs build, which pointed at a `conf.py` path that does
  not exist, and install the package itself so the API docs are generated
- Modernize the Sphinx configuration and drop the 2015 `sphinx-quickstart`
  boilerplate, including the duplicated `docs/Makefile` and `docs/make.bat`
  now that `make docs` builds the documentation
- Document the development workflow and the installation requirements in the
  README
- Fix the documented `config.option` example, the `RecursiveSearch`
  default arguments, the custom loader example, and several dead links
- Rewrite the Makefile around uv (setup, update-deps, fix-lock, lint,
  format, typecheck, test, coverage, docs, build, release)
- Declare an explicit build backend (hatchling)
- Track the latest version of every development dependency
- Add type checking with `ty`
- Enable a much stricter set of ruff rules
- Replace `os.path` with `pathlib` across the discovery chain
- Skip the parameter store tests when the optional `aws` feature is not
  installed, instead of failing to collect the test suite

## 2.3.0

- Modernize the project (thanks @hartungstenio)
- Add support for Python 3.10, 3.11, 3.12 and 3.13
- Update the codebase to use python>=3.9 features
- Replace hatch with uv
- Add support for CI/CD with GitHub Actions
- Update README.rst badges

## 2.2.1

- Fix JSON cast for already parsed default configuration

## 2.2.0

- Add new cast `config.json` for JSON configurations

## 2.1.0

- Add (optional) support for AWSParameterStore. To enable it install
  `prettyconf[aws]` (thanks @ronaldotd)
- Replace nosetest -> pytest
- Implemented new .env parser with multiline support (thanks @jaysonsantos)
- Update and improve `casts` session documentation (thanks @hernantz)

## 2.0.1

- Hopeful quick and dirty fix of the discovery system (do not install version 2.0.0)

## 2.0.0

- Refactor strategy to find configuration files (thanks to @hernantz)
- Lots of improvements on documentation
- Dropped support for py2
- Dropped tox support

## 1.2.3

- Fix a blocker issue with `config.eval` cast and add a test to prevent regressions
- Add more informations about python-decouple vs. prettyconf at FAQ (Fixes #16 again)

## 1.2.2

- Remove testfixtures requirements (it's broken with pypy)

## 1.2.1

- New cast type: config.eval (uses `ast.literal_eval` to cast python settings)
- 3rd-party suggestion: dj-email-url parser in documentation

## 1.2.0

- New cast type: config.tuple (converts a comma-separated string in tuple)

## 1.1.2

- Ignore errors in `make clean`

## 1.1.1

- Fix a brown paper bug in the last release
- Force test running in `make release` target
- Add "pragma: no cover" in abstract methods

## 1.1.0

- Skip discovering files inside not-directory paths (eg. `.egg`, `.zip`
  or wheel packages)

## 1.0.1

- Fix a issue that breaks .ini/.cfg loader with "broken" files

## 1.0.0

- First stable release! hooray!
- Make configuration load lazy to make possible change root_path and
  starting_path in prettyconf.config
- Default root_path is "/" instead of $HOME (backward incompatible change)
- Add missing requirements in requirements.txt and make tox use it.
- Small PEP-8 and code formatting fixes

## 0.4.1

- Add MacOSX travis builds.

## 0.4.0

- Add `root_path` to stop looking indefinitely for configuration files until the OS root path
- Add advanced usage docs
- Include a simple (but working) tox configuration for py27 + py34 to the project

## 0.3.3

- Start a structure to make a better documentation with sphinx and publish it at Read the Docs

## 0.3.2

- Stop directories from being traversed up when valid configurations were found.
- Validates invalid unicode data on INI files (and skip them)
- Better Python3 support with use of ConfigParser.read_file
- Code cleanup
- More test cases for ConfigurationDiscovery added

## 0.3.1

- Fix a bad behaviour that make impossible to define a None default

## 0.3.0

- Make config.{cast} shortcuts easier to use. This change breaks backward compatibility.

## 0.2.2

- Fix an issue with .env parser that breaks with unquoted URL values
- Fix an issue with magic `_get_path` used by config discovery (thanks @bertonha)

## 0.2.0

- Add basic documentation

## 0.1.1

- Fix a small issue in README.txt formatting

## 0.1

- First version
