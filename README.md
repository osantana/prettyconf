# prettyconf

[![Coverage Status](https://coveralls.io/repos/osantana/prettyconf/badge.svg?branch=main)](https://coveralls.io/r/osantana/prettyconf?branch=main)
[![Docs](https://readthedocs.org/projects/prettyconf/badge/?version=latest)](https://readthedocs.org/projects/prettyconf/?badge=latest)
[![Codacy](https://app.codacy.com/project/badge/Grade/e5caa8df7068427b829fb1f9760de3bc)](https://app.codacy.com/gh/osantana/prettyconf/dashboard?utm_source=gh&utm_medium=referral&utm_content=&utm_campaign=Badge_grade)

Pretty Conf is a Python library created to make easy the separation of
configuration and code following the recommendations of
[12 Factor](https://12factor.net/)'s topic about configs.

It is strongly inspired in
[python-decouple](https://github.com/henriquebastos/python-decouple) and both
provides a similar API. It is framework agnostic and works the same way under
Django, Flask, FastAPI or a plain command line script.

## Installation

```sh
pip install prettyconf
```

`prettyconf` can also read settings from the AWS Parameter Store and from the
secret managers of AWS, Google Cloud and Azure. Install the optional feature of
the provider you use:

```sh
pip install prettyconf[aws]
pip install prettyconf[google]
pip install prettyconf[azure]
```

`prettyconf` requires Python 3.13 or newer.

## Documentation

You can find `prettyconf` documentation at
[Read the Docs](https://prettyconf.readthedocs.io/) website.

## Development

The project uses [uv](https://docs.astral.sh/uv/) and a `Makefile` as its entry
point. `make setup` bootstraps everything, installing uv first if it is missing:

```sh
make setup
```

The remaining targets are listed by `make help`:

| Target             | What it does                                          |
|--------------------|-------------------------------------------------------|
| `make test`        | run the test suite (`ARGS="-k name"` to filter)       |
| `make test-all`    | run the test suite on every supported python          |
| `make coverage`    | run the test suite with a coverage report             |
| `make lint`        | check the code with ruff                              |
| `make format`      | reformat and auto-fix the code with ruff              |
| `make typecheck`   | check the types with ty                               |
| `make docs`        | build the HTML documentation                          |
| `make build`       | build the sdist and the wheel                         |
| `make update-deps` | upgrade every dependency and refresh `uv.lock`        |

Any target accepts a `PYTHON` variable to run against another supported
interpreter, each one in its own virtualenv:

```sh
make test PYTHON=3.13
```

Before opening a pull request, make sure that `make lint`, `make typecheck` and
`make test` are passing. Describe your change with enough details for someone to
review it without having to open the linked issue.

Version 4.0 was the last release with breaking changes, so we can't accept pull
requests that remove or rename something described in the documentation, or that
change a default value. If you need to rename something, keep the old name working
and make it emit a `DeprecationWarning`. The
[Compatibility](https://prettyconf.readthedocs.io/en/latest/compatibility.html)
page explains these rules.

If your change affects the users of the library, add it to `CHANGES.md` under the
version of the next release. The `make release` command creates a GitHub release
with the content of that section, and then GitHub Actions publishes the package to
PyPI. After updating the version in `pyproject.toml`, use `make release-notes` to
see this content before the release.
