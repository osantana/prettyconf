# Changelog

## 4.2.0

- Add `collect_errors()` to report every missing or invalid setting at
  once. Use it as `with collect_errors():` around your settings and you
  will get a single `ConfigurationGroupError` with all the errors at the
  end of the block.

## 4.1.0

- Add `SecretLoader` to read settings from AWS Secrets Manager, Google
  Secret Manager and Azure Key Vault:
  `SecretLoader(AwsSecret("prod/app"))`. Use `AwsSecret`, `GoogleSecret`
  or `AzureSecret`, and install the optional feature `aws`, `google` or
  `azure`. You can also give it a source of your own to read from another
  provider.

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

- Before upgrading, install the last 3.x release with
  `pip install "prettyconf<4"`, run your project and its tests with
  `python -W error::DeprecationWarning` and fix the errors you get. That
  release emits a `DeprecationWarning` for almost everything we removed or
  changed in 4.0. The only exception is the support for Python 3.10, 3.11
  and 3.12. After that, install 4.0 using Python 3.13 or newer.

### Backward incompatible changes

- Drop support for Python 3.10, 3.11 and 3.12. The minimum supported
  version is now 3.13. If you use an older version, `pip` and `uv` will
  install the last 3.x release.
- Casts must be instances of `AbstractCast`. Passing `int`, `bool`, a plain
  function or a lambda was deprecated in 3.1.0 and now raises `TypeError`.
  Use the `config.*` casts, or inherit from `AbstractCast` to write your
  own. This also applies to the casts between the brackets of
  `config.list[...]`, `config.tuple[...]` and `config.base64[...]`. Type
  checkers now report this error too.
- Remove the exception names deprecated in 3.0.0:
  `ConfigurationException`, `InvalidConfiguration`, `InvalidPath`,
  `UnknownConfiguration`, `InvalidConfigurationFile` and
  `MissingSettingsSection`. Use the names with the `Error` suffix.
- Remove `IniFile.parser`, `EnvFile.configs` and `CommandLine.configs`,
  deprecated in 3.2.0. If you need the `ConfigParser` of an `IniFile`, use
  `content_format.parser`. In the other cases, get the values from the
  loader itself, or write a source if you want to provide your own values.
- `AwsParameterStore` doesn't use `us-east-1` as the default region
  anymore. This default was deprecated in 3.3.0. If you don't pass
  `region_name`, `boto3` gets the region from `AWS_DEFAULT_REGION` or from
  the AWS configuration files.

### Other changes

- This is the last release with breaking changes. The documentation has a
  new Compatibility page that explains what you can rely on from now on.
- Add `DirectorySource` to read settings from a directory with one file per
  setting, like the secrets mounted by Docker and Kubernetes:
  `Loader(DirectorySource("/run/secrets"), KeyValueFormat())`. It only
  reads a file when you ask for its setting, so you get the new value of a
  rotated secret on the next lookup.
- Add `TomlFormat` to read settings from a TOML file, or from a table in
  it: `Loader(FileSource("pyproject.toml"), TomlFormat("tool.myapp"))`.
- Add a `ttl` keyword argument to `Loader`. Once this time has passed, the
  next lookup reads the source again. Use it if the values can change while
  your application is running.
- Add support for `config.json[dict]` and `config.json[list]`. They raise
  `InvalidConfigurationError` if the JSON document has another type, and
  type checkers infer `dict[str, Any]` or `list[Any]` instead of `Any`.
  They don't validate the keys and values of the document.

## 3.3.1

- Fix `config.list` and `config.tuple` when the value already is a list or a
  tuple, like a `default` or a value read with `JsonFormat`. They used to
  join all the elements, so `default=["a", "b"]` returned `["ab"]` and a
  list of numbers raised `TypeError`. Now they apply the cast to each
  element.
- Fix `config.list` and `config.tuple` when the value is not a text or a
  sequence, like `default=None`. They used to raise a `TypeError` without
  the name of the setting or, with a `dict`, return all its keys joined in a
  single element. Now they raise `InvalidConfigurationError` like the other
  casts.
- Fix `Boolean(values)` when `values` is not a `dict`. It used to ignore
  other types of mappings and lists of pairs, and you would only have the
  default values. Now it accepts anything that you can pass to `dict()`, and
  raises `TypeError` or `ValueError` if you pass something else.

## 3.3.0

### Deprecations

- `AwsParameterStore` emits a `DeprecationWarning` if you don't pass
  `region_name`. In this case it uses `us-east-1`, even if you have another
  region in `AWS_DEFAULT_REGION` or in the AWS configuration files. In 4.0
  it will use the region that `boto3` finds there. If you want that now,
  pass `region_name=None`. If you need a fixed region, pass its name.

## 3.2.0

### Deprecations

- `IniFile.parser`, `EnvFile.configs` and `CommandLine.configs` emit a
  `DeprecationWarning` when you read or change them, and we will remove them
  in 4.0. They are internal details of the loaders that we only kept in
  3.1.0 for compatibility. If you need the `ConfigParser` of an `IniFile`,
  use `content_format.parser`. In the other cases, get the values from the
  loader itself, or write a source if you want to provide your own values.

## 3.1.0

### Backward incompatible changes

- `IniFile` and `AwsParameterStore` no longer hide errors. `IniFile` raises
  `InvalidConfigurationFileError` if it can't parse the file and
  `MissingSettingsSectionError` if the file doesn't have the `[settings]`
  section. `AwsParameterStore` raises the exception it got from `boto3` if
  it can't reach the parameter store. `prettyconf` used to skip these
  loaders, so an application with the wrong AWS credentials or a typo in an
  `.ini` file would start with the `default` of every setting. It still
  skips files that don't exist. If you also run your code without access to
  AWS, don't include `AwsParameterStore` in `config.loaders` there.
- `config.eval` raises `InvalidConfigurationError` if the value is invalid.
  It used to raise the `ValueError` or `SyntaxError` it got from
  `ast.literal_eval`. If your code catches these exceptions, change it to
  catch `InvalidConfigurationError`.

### Other changes

- Add a `wrapper` argument to `config()`. `prettyconf` calls it with the
  value returned by the cast:
  `config("PIN", cast=config.int, wrapper=config.secret)`.
- Add the `config.secret` wrapper to keep secrets out of logs. It returns a
  `SecretValue`, which is printed as `***`, and you call `reveal()` to get
  the real value. You can't use it as a string in `json.dumps` or in a
  concatenation. Type checkers know the type of the value inside it, so the
  example above returns a `SecretValue[int]`.
- Add the `config.int` and `config.float` casts. Unlike `cast=int`, they
  raise `InvalidConfigurationError` with the name of the variable and
  without the value in the message.
- Add the `config.decimal` and `config.path` casts, for `decimal.Decimal`
  and `pathlib.Path`.
- Add the `config.timedelta` cast, which reads a duration into a
  `datetime.timedelta`: a number of seconds, or numbers with the units
  `ms`, `s`, `m`, `h` and `d`, as in `500ms` or `1h30m`.
- Add the `config.url` cast, which returns the result of
  `urllib.parse.urlsplit` after checking that the value has a scheme
  followed by `://` and a valid port.
- Add `minimum` and `maximum` arguments to `Integer`, `Float`, `Decimal` and
  `Timedelta`: `cast=Integer(minimum=1, maximum=65535)`. They raise
  `InvalidConfigurationError`, with the limit in the message, if the value
  is outside the limits.
- Add the `config.enum` cast: `config.enum(LogLevel)` accepts the name or
  the value of a member and returns the member. If it can't find the member,
  the error message has a list of the valid names.
- Add support for casts between the brackets of `config.list` and
  `config.tuple`. For example, `config.list[config.int]` returns a
  `list[int]`.
- Add support for casts between the brackets of `config.base64`. For
  example, `config.base64[config.json]` decodes the value and reads the
  result as JSON. It decodes the content as UTF-8, or with the encoding you
  passed to `Base64`.
- Reorganize the list of builtin casts in the documentation.
- `config.eval` is now a cast object like the others, instead of a plain
  function, and its error message no longer includes the value.
- Add namespaces: `config["AUTH0_"]` returns a configuration that adds the
  prefix to every name, so `config["AUTH0_"]("TOKEN")` reads
  `AUTH0_TOKEN`. Namespaces can be nested and take the same arguments as
  `config`.
- Split the loaders into sources and formats. A source knows where the
  configuration lives (`EnvironmentSource`, `FileSource`,
  `CommandLineSource`, `ParameterStoreSource`) and a format turns its
  content into names and values (`KeyValueFormat`, `EnvFormat`,
  `IniFormat`, `JsonFormat`). Use `Loader` to combine them:
  `Loader(FileSource("secrets.json"), JsonFormat())`. If you need to read
  from a vault or from another file format, you can write a small class
  instead of a whole loader. The arguments, attributes and behaviour of the
  existing loaders didn't change.
- `IniFile` and `RecursiveSearch` skip directories with names ending in
  `.ini` or `.cfg`, like `EnvFile` already did, instead of raising
  `IsADirectoryError`.
- `RecursiveSearch` skips all the files it can't parse. Before that,
  `config()` would raise an exception from `configparser` if it found a
  `tox.ini` or `setup.cfg` with a duplicated option, or a
  `UnicodeDecodeError` if the `.env` was not a text file.
- `AbstractCast` accepts the type returned by the cast between brackets:
  `class Percentage(AbstractCast[float])`. This also fixes the type that
  PyCharm infers for `config.base64`, `Base64("utf-8")` and
  `config.option(...)`.
- Add support for Python 3.15.
- Compare prettyconf to pydantic-settings in the FAQ.
- Update the action that publishes to PyPI to 1.14.3 and `urllib3` in the
  lock file to 2.8.0 to fix three security alerts. We only use them to
  develop and release the project, so `pip install prettyconf` doesn't
  install any of them.

### Deprecations

- `config()` emits a `DeprecationWarning` if you pass a cast that is not an
  instance of `AbstractCast`, like the native types (`cast=int`,
  `cast=bool`, `cast=list`), plain functions and lambdas. They will stop
  working in the next major release. Native types don't work well as casts
  because `bool("false")` returns `True` and `list("a,b")` splits the string
  into characters. Use the `config.*` casts, or inherit from `AbstractCast`
  to write your own.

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
