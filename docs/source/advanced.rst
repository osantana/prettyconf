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

You can create a loader by combining two parts: a *source*, which knows where the
configuration lives and how to fetch it, and a *format*, which turns the fetched
content into names and values. The ``Loader`` class puts one of each together.
It also applies ``var_format`` to the names and, by default, reads the source
only once.

Most of the loaders that come with prettyconf are built this way. For example,
``EnvFile`` is a ``FileSource`` with an ``EnvFormat``, and ``Environment`` is an
``EnvironmentSource`` with a ``KeyValueFormat``, which is the format to use when
the source already returns names and values.

================================================= ==========================================
``prettyconf.sources``                            reads
================================================= ==========================================
``EnvironmentSource()``                           ``os.environ``
``FileSource(path)``                              the text of a file
``DirectorySource(path)``                         a directory with one file per setting
``CommandLineSource(parser)``                     the arguments of an ``argparse`` parser
``ParameterStoreSource(path, get_client)``        the AWS Parameter Store
``SecretsManagerSource(secret_id, get_client)``   the text of a secret in AWS Secrets Manager
================================================= ==========================================

======================== ====================================================
``prettyconf.formats``   parses
======================== ====================================================
``KeyValueFormat()``     names and values, used as they are
``EnvFormat()``          the text of a ``.env`` file
``IniFormat(section)``   one section of an ``.ini`` file
``JsonFormat()``         a JSON object
``TomlFormat(table)``    a TOML document, or one table of it
======================== ====================================================

Secrets mounted as files
~~~~~~~~~~~~~~~~~~~~~~~~

Docker and Kubernetes can mount secrets in a container as a directory with one
file per secret. The name of the file is the name of the secret, and its content
is the value. Use ``DirectorySource`` to read settings from a directory like
that:

.. code-block:: python

    from prettyconf import config
    from prettyconf.formats import KeyValueFormat
    from prettyconf.loaders import Environment, Loader
    from prettyconf.sources import DirectorySource

    secrets = Loader(DirectorySource("/run/secrets"), KeyValueFormat(), var_format=str.lower)
    config.loaders = [Environment(), secrets]

    DB_PASSWORD = config("DB_PASSWORD", wrapper=config.secret)  # reads /run/secrets/db_password

``DirectorySource`` only reads a file when you ask for its setting. If someone
rotates a secret, you get the new value on the next lookup, and if one of the
files isn't a text file, you only get an error when you ask for that setting. It
removes the line breaks at the end of each file, and ignores subdirectories and
files with names starting with a dot. If the directory doesn't exist, as usually
happens on a development machine, prettyconf skips the loader.

.. _secrets-manager:

Secrets in AWS Secrets Manager
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``SecretsManagerSource`` gets a secret from AWS Secrets Manager by its name or
ARN. It is common to store several settings in the same secret as a JSON object,
so most of the time you will use it with ``JsonFormat``:

.. code-block:: python

    from prettyconf import config
    from prettyconf.formats import JsonFormat
    from prettyconf.loaders import Environment, Loader
    from prettyconf.sources import SecretsManagerSource

    config.loaders = [Environment(), Loader(SecretsManagerSource("prod/app"), JsonFormat())]

    DATABASE_URL = config("DATABASE_URL", wrapper=config.secret)

This source depends on ``boto3``, so you need to install ``prettyconf`` with the
optional feature ``aws`` (``pip install prettyconf[aws]``). By default it uses
the region and the credentials that ``boto3`` finds in your environment. If you
need a different configuration, pass a function that returns the client:

.. code-block:: python

    import boto3


    def get_client():
        return boto3.client("secretsmanager", region_name="eu-west-1")


    secrets = Loader(SecretsManagerSource("prod/app", get_client), JsonFormat())

If the secret doesn't exist, or if your credentials don't have access to it,
``config()`` raises the exception it got from ``boto3``. If prettyconf skipped the
loader in these cases, your application would start with the default values and
you wouldn't notice a typo in the name of the secret. If you also run your code
without access to AWS, on a development machine for example, don't include this
loader in ``config.loaders`` there.

``SecretsManagerSource`` decodes binary secrets as UTF-8, and ``config()`` raises
an ``InvalidConfigurationFileError`` exception if it can't decode them.

.. versionadded:: 4.1.0

Settings in a TOML file
~~~~~~~~~~~~~~~~~~~~~~~

Use ``TomlFormat`` to read settings from a TOML file. If they are inside a
table, pass the name of this table, with dots for nested tables:

.. code-block:: python

    from prettyconf import config
    from prettyconf.formats import TomlFormat
    from prettyconf.loaders import Loader
    from prettyconf.sources import FileSource

    config.loaders = [Loader(FileSource("pyproject.toml"), TomlFormat("tool.myapp"))]

    DEBUG = config("debug", default=False, cast=config.boolean)
    HOSTS = config("hosts", default=[])

Unlike environment variables, which are always text, TOML and JSON values already
have a type. You can still use casts with them: ``config.int`` accepts numbers,
``config.boolean`` accepts booleans, and ``config.list`` accepts arrays and
applies the cast between brackets to each element.

Reading a source again
~~~~~~~~~~~~~~~~~~~~~~

By default, a loader reads its source once and keeps the values in memory. If
these values can change while your application is running, like credentials that
are rotated by a vault, pass a ``ttl`` to the loader. Once this time has passed,
the next lookup will read the source again:

.. code-block:: python

    import datetime

    vault = Loader(SecretsManagerSource("prod/app"), JsonFormat(), ttl=datetime.timedelta(minutes=5))

This only makes a difference if you call ``config()`` while the application is
running. If you store the value in a constant of your settings module, Python sets
it when it imports the module and the loader can't update it later. If the source
fails when the loader tries to read it again, ``config()`` raises the exception.

Writing a format or a source
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If prettyconf doesn't support the file format you use, you can write your own.
For example, say you want to read YAML files:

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

You can also write a source to get your settings from somewhere else. The example
below reads a secret from Google Cloud Secret Manager. Since this secret is a
JSON object with several settings, we can reuse ``JsonFormat``:

.. code-block:: python

    from google.cloud import secretmanager
    from prettyconf import config
    from prettyconf.formats import JsonFormat
    from prettyconf.loaders import Environment, Loader
    from prettyconf.sources import AbstractSource


    class GoogleSecretSource(AbstractSource[str]):
        def __init__(self, name):
            self.name = name

        def __str__(self):
            return self.name

        def read(self) -> str:
            client = secretmanager.SecretManagerServiceClient()
            response = client.access_secret_version(name=self.name)
            return response.payload.data.decode()


    secret = GoogleSecretSource("projects/my-project/secrets/app/versions/latest")
    config.loaders = [Environment(), Loader(secret, JsonFormat())]

    DATABASE_URL = config("DATABASE_URL", wrapper=config.secret)

The type between brackets is the type of the content that the source returns and
the format receives, so an ``AbstractSource[str]`` must be used with an
``AbstractFormat[str]``. Type checkers use it to find wrong combinations, like a
``FileSource`` with a ``KeyValueFormat``.

Some exceptions have a special meaning when you write a source or a format:

* ``SourceNotFoundError`` - raise it in the source when the place it reads from
  doesn't exist but that isn't a problem, like an optional file. prettyconf will
  skip the loader.
* ``InvalidConfigurationFileError`` - raise it in the format when the content
  can't be parsed. The loader adds the name of the source to the message.
* ``KeyError`` - be careful with this one in the ``read()`` method. If your code
  raises it by accident, prettyconf will think that the loader doesn't have the
  setting and will try the next one, hiding the error from you.

prettyconf doesn't handle any other exception. If a client library raises one
because your credentials are wrong, for example, you will get it when you call
``config()``.

.. versionadded:: 3.1.0

If a source and a format are not enough for what you need, you can extend
:py:class:`AbstractConfigurationLoader<prettyconf.loaders.AbstractConfigurationLoader>`.
It is important to raise a ``KeyError`` exception from ``__getitem__`` when the
loader doesn't have the setting, so prettyconf knows that it has to keep looking
down the loaders chain.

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


