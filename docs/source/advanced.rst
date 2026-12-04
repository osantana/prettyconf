Advanced Usage
--------------


Most of the time you can use the ``prettyconf.config`` function to get your
settings and use the ``prettyconf``'s standard behaviour. But some times
you need to change this behaviour.

To make this changes possible you can always create your own
``Configuration()`` instance and change its default behaviour:

.. code-block:: python

    from prettyconf import Configuration

    config = Configuration()

.. warning:: ``prettyconf`` looks for configuration files on the filesystem, so
   it will not find files packed inside an archive, such as a zipapp or a
   wheel that is never unpacked.


.. _discovery-customization:

Customizing the configuration discovery
+++++++++++++++++++++++++++++++++++++++

By default the library will use the environment and the directory of the file
where ``config()`` was called as the start directory to look for a ``.env``
configuration file.  Consider the following file structure:

.. code-block:: text

    project/
      app/
        .env
        config.ini
        settings.py

If you call ``config()`` from ``project/app/settings.py`` the library will
inspect the environment and then look for configuration files at
``project/app``.

You can change that behaviour, by customizing configuration loaders to look at
a different ``path`` when instantiating your ``Configuration()``:

.. code-block:: python

    # Code example in project/app/settings.py
    import os

    from prettyconf import Configuration
    from prettyconf.loaders import Environment, EnvFile

    project_path = os.path.realpath(os.path.join(os.path.dirname(__file__), '..'))
    env_file = f"{project_path}/.env"
    config = Configuration(loaders=[Environment(), EnvFile(filename=env_file)])

The example above will start looking for configuration in the environment and
then in a ``.env`` file at ``project/`` instead of ``project/app``.

Because ``config`` is nothing but an already instantiated ``Configuration`` object,
you can also alter this ``loaders`` attribute in ``prettyconf.config`` before using it:

.. code-block:: python

    # Code example in project/app/settings.py
    import os

    from prettyconf import config
    from prettyconf.loaders import Environment, EnvFile

    project_path = os.path.realpath(os.path.join(os.path.dirname(__file__), '..'))
    env_file = f"{project_path}/.env"
    config.loaders = [Environment(), EnvFile(filename=env_file)]

Read more about how loaders can be configured in the :doc:`loaders section<loaders>`.

.. _variable-naming:

Naming conventions for variables
++++++++++++++++++++++++++++++++

There happen to be some formatting conventions for configuration parameters
based on where they are set. For example, it is common to name environment
variables in uppercase:

.. code-block:: sh

    $ DEBUG=yes OTHER_CONFIG=10 ./app.py

but if you were to set this config in an ``.ini`` file, it should probably be
in lower case:

.. code-block:: ini

    [settings]
    debug=yes
    other_config=10

command line arguments have yet another convention:

.. code-block:: sh

    $ ./app.py --debug=yes --another-config=10

Prettyconf lets you follow these aesthetic patterns by setting a
``var_format`` function when instantiating the :doc:`loaders<loaders>`.

By default, the :py:class:`Environment<prettyconf.loaders.Environment>` is
instantiated with ``var_format=str.upper`` so that lookups play nice with the
env variables.

.. code-block:: python

    from prettyconf import Configuration
    from prettyconf.loaders import Environment

    config = Configuration(loaders=[Environment(var_format=str.upper)])
    debug = config('debug', default=False, cast=config.boolean)  # lookups for DEBUG=[yes|no]


.. _writing-loaders:

Writing your own loader
+++++++++++++++++++++++

A loader is made of two parts. A *source* knows where the configuration lives
and how to fetch it. A *format* turns what the source fetched into names and
values. ``Loader`` joins one of each, translates the names with ``var_format``
and reads the source only once.

The loaders that come with prettyconf are built this way. ``EnvFile`` is a
``FileSource`` with an ``EnvFormat``, and ``Environment`` is an
``EnvironmentSource`` with a ``KeyValueFormat``, the format for sources that
already give names and values.

============================================ ==========================================
``prettyconf.sources``                       reads
============================================ ==========================================
``EnvironmentSource()``                      ``os.environ``
``FileSource(path)``                         the text of a file
``DirectorySource(path)``                    a directory with one file per setting
``CommandLineSource(parser)``                the arguments of an ``argparse`` parser
``ParameterStoreSource(path, get_client)``   the AWS Parameter Store
============================================ ==========================================

======================== ====================================================
``prettyconf.formats``   parses
======================== ====================================================
``KeyValueFormat()``     nothing, the content already is names and values
``EnvFormat()``          the text of a ``.env`` file
``IniFormat(section)``   one section of an ``.ini`` file
``JsonFormat()``         a JSON object
``TomlFormat(table)``    a TOML document, or one table of it
======================== ====================================================

Secrets mounted as files
~~~~~~~~~~~~~~~~~~~~~~~~

Docker and Kubernetes hand secrets to a container as a directory with one file
per secret, where the name of the file is the name of the secret and its
content is the value. ``DirectorySource`` reads that directory:

.. code-block:: python

    from prettyconf import config
    from prettyconf.formats import KeyValueFormat
    from prettyconf.loaders import Environment, Loader
    from prettyconf.sources import DirectorySource

    secrets = Loader(DirectorySource("/run/secrets"), KeyValueFormat(), var_format=str.lower)
    config.loaders = [Environment(), secrets]

    DB_PASSWORD = config("DB_PASSWORD", wrapper=config.secret)  # reads /run/secrets/db_password

Each file is read when its setting is asked for, so a secret that was rotated
is seen on the next lookup and a file that is not text only fails for the
setting that names it. The line break at the end of the file is dropped. Files
whose name starts with a dot and subdirectories are not settings. When the
directory does not exist, on your machine for example, the loader is skipped.

Settings in a TOML file
~~~~~~~~~~~~~~~~~~~~~~~

``TomlFormat`` reads a TOML document. Give it the name of a table to read the
settings from there, with dots for a table inside another:

.. code-block:: python

    from prettyconf import config
    from prettyconf.formats import TomlFormat
    from prettyconf.loaders import Loader
    from prettyconf.sources import FileSource

    config.loaders = [Loader(FileSource("pyproject.toml"), TomlFormat("tool.myapp"))]

    DEBUG = config("debug", default=False, cast=config.boolean)
    HOSTS = config("hosts", default=[])

TOML values have types, and so do the ones of ``JsonFormat``. The casts take
them as they take text: a number goes through ``config.int``, a boolean
through ``config.boolean``, and an array through ``config.list``, which applies
the cast between its brackets to each element.

Reading a source again
~~~~~~~~~~~~~~~~~~~~~~

A loader reads its source once and keeps what it read. For a source whose
values change while the application runs, a vault that rotates credentials for
example, give the loader a ``ttl``. After that time the next lookup reads the
source again:

.. code-block:: python

    import datetime

    vault = Loader(SecretsManagerSource("prod/app"), JsonFormat(), ttl=datetime.timedelta(minutes=5))

This only matters for code that calls ``config()`` while the application runs.
A setting read once at import time keeps the value it got. When the source
fails during one of these readings, the error reaches the ``config()`` call
that caused it. ``SecretsManagerSource`` is the example source shown below.

Writing a format or a source
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To read a file in a format prettyconf does not have, write the format. This one
reads YAML:

.. code-block:: python

    import yaml
    from prettyconf import config
    from prettyconf.exceptions import InvalidConfigurationFileError
    from prettyconf.formats import AbstractFormat
    from prettyconf.loaders import Loader
    from prettyconf.sources import FileSource


    class YamlFormat(AbstractFormat[str]):
        def parse(self, content: str):
            try:
                return yaml.safe_load(content) or {}
            except yaml.YAMLError as ex:
                raise InvalidConfigurationFileError("Invalid YAML content") from ex


    config.loaders = [Loader(FileSource("config.yml"), YamlFormat())]

To read from a place prettyconf does not know, write the source. This one
fetches a secret from AWS Secrets Manager. The secret is a JSON object with
several settings, so ``JsonFormat`` does the rest:

.. code-block:: python

    import boto3
    from prettyconf import config
    from prettyconf.formats import JsonFormat
    from prettyconf.loaders import Environment, Loader
    from prettyconf.sources import AbstractSource


    class SecretsManagerSource(AbstractSource[str]):
        def __init__(self, secret_id):
            self.secret_id = secret_id

        def read(self) -> str:
            client = boto3.client("secretsmanager")
            return client.get_secret_value(SecretId=self.secret_id)["SecretString"]


    config.loaders = [Environment(), Loader(SecretsManagerSource("prod/app"), JsonFormat())]

    DATABASE_URL = config("DATABASE_URL", wrapper=config.secret)

The type between the brackets is what the source reads and what the format
parses: ``AbstractSource[str]`` goes with ``AbstractFormat[str]``. A type
checker reports a ``FileSource`` joined with a ``KeyValueFormat``.

Errors follow one rule. When the place a source reads from does not exist and
that is a normal situation, like an optional file, the source raises
``SourceNotFoundError`` and the loader is skipped. Any other exception, a
rejected credential for example, reaches the code that called ``config()``. A
format raises ``InvalidConfigurationFileError`` for content it cannot parse,
and the loader adds the name of the source to the message.

.. versionadded:: 3.1.0

When a source and a format do not describe what you need, extend
:py:class:`AbstractConfigurationLoader<prettyconf.loaders.AbstractConfigurationLoader>`.
Raise ``KeyError`` from ``__getitem__`` when the loader does not have the
setting. That is how prettyconf knows it has to keep looking down the chain.

.. autoclass:: prettyconf.loaders.AbstractConfigurationLoader

.. code-block:: python

    from prettyconf import config
    from prettyconf.loaders import AbstractConfigurationLoader


    class Constants(AbstractConfigurationLoader):
        def __init__(self, values):
            self.values = values

        def __repr__(self):
            return f"Constants({self.values})"

        def __contains__(self, item):
            return item in self.values

        def __getitem__(self, item):
            return self.values[item]


    config.loaders = [Constants({"DEBUG": "off"})]


