Configuration Loaders
---------------------

Loaders are in charge of loading configuration from various sources, like
``.ini`` files or *environment* variables. Loaders are meant to be chained, so
that prettyconf checks one by one for a given configuration variable.

Prettyconf comes with some loaders already included in ``prettyconf.loaders``.
You can also create your own loaders by combining a source and a format. See
:ref:`writing-loaders`.

.. seealso::
    Some loaders include a ``var_format`` callable argument, see
    :ref:`variable-naming` to read more about its purpose.



Environment
+++++++++++

.. autoclass:: prettyconf.loaders.Environment

The ``Environment`` loader gets configuration from ``os.environ``. Since it
is a common pattern to write env variables in caps, the loader accepts a
``var_format`` function to pre-format the variable name before the lookup
occurs. By default it is ``str.upper()``.

.. code-block:: python

    from prettyconf import config
    from prettyconf.loaders import Environment


    config.loaders = [Environment(var_format=str.upper)]
    config('debug')  # will look for a `DEBUG` variable


EnvFile
+++++++

.. autoclass:: prettyconf.loaders.EnvFile

The ``EnvFile`` loader gets configuration from ``.env`` file. If the file
doesn't exist, this loader will be skipped without raising any errors. If it
exists but isn't a text file, the loader raises an
``InvalidConfigurationFileError`` exception.

.. code-block:: text

    # .env file
    DEBUG=1


.. code-block:: python

    from prettyconf import config
    from prettyconf.loaders import EnvFile


    config.loaders = [EnvFile(filename='.env', var_format=str.upper)]
    config('debug')  # will look for a `DEBUG` variable


The syntax of the file is similar to the one used by a shell:

.. code-block:: text

    # a comment on its own line
    DEBUG=1              # and a trailing comment, introduced by a spaced `#`
    PASSWORD=abc#123     # not a comment: `#` glued to the value is kept
    ESCAPED=a\#b         # a backslash escapes the next character: `a#b`
    QUOTED="spam eggs"   # quotes preserve spaces and are stripped
    MULTILINE=first\
    second               # a trailing backslash continues the value

If you also load this file in a shell, with ``source .env`` for example, be careful
with the differences. ``EnvFile`` accepts spaces around the ``=`` and in values
without quotes, but it doesn't expand variables like ``$HOME`` and doesn't support
lines starting with ``export``. It also handles the backslash as an escape inside
single quotes, while a shell keeps it in the value.

.. versionchanged:: 3.0.0
    Comments and escaping used to be handled differently: any unquoted ``#``
    started a comment, and a backslash was kept in the value. Values such as
    ``PASSWORD=abc#123`` were truncated at the ``#``.

.. versionchanged:: 4.0.0
    The ``configs`` attribute, a dict with the content of the file, was deprecated
    in 3.2.0 and is now removed. Get the values from the loader instead. If you
    used this attribute to change the values, write a source to provide them. See
    :ref:`writing-loaders`.

.. note::
    You might want to use dump-env_, a utility to create ``.env`` files.


.. _`dump-env`: https://github.com/sobolevn/dump-env


IniFile
+++++++

.. autoclass:: prettyconf.loaders.IniFile

The ``IniFile`` loader gets configuration from ``.ini`` or ``.cfg`` files. If
the file doesn't exist, this loader will be skipped without raising any errors.

If the file exists but has a syntax error, the loader raises an
``InvalidConfigurationFileError`` exception. If the ``[settings]`` section is
missing, it raises ``MissingSettingsSectionError``. Since you chose this file
explicitly, ``prettyconf`` doesn't hide the problem by trying the next loader.

Python's ``configparser`` reads these files and gives ``%`` a special meaning,
so write ``%%`` when a value has a percent sign. With ``password = 50%off``,
``config("password")`` raises ``InvalidConfigurationFileError``, and with
``password = 50%%off`` it returns ``50%off``.

.. versionchanged:: 3.1.0
    ``prettyconf`` used to skip files with these problems without raising any
    errors, and would try the next loader or use the ``default``.

.. versionchanged:: 4.0.0
    The ``parser`` attribute, with the ``ConfigParser`` used to read the file, was
    deprecated in 3.2.0 and is now removed. Use ``content_format.parser``
    instead.


CommandLine
+++++++++++

.. autoclass:: prettyconf.loaders.CommandLine

This loader lets you extract configuration variables from parsed CLI arguments.
By default it works with `argparse`_ parsers.


.. code-block:: python

    from prettyconf import Configuration, NOT_SET
    from prettyconf.loaders import CommandLine

    import argparse


    parser = argparse.ArgumentParser(description='Does something useful.')
    parser.add_argument('--debug', '-d', dest='debug', default=NOT_SET, help='set debug mode')

    config = Configuration(loaders=[CommandLine(parser=parser)])
    print(config('debug', default=False, cast=config.boolean))


Something to notice here is the :py:const:`NOT_SET<prettyconf.loaders.NOT_SET>` value. CLI parsers often force you
to put a default value so that they don't fail. In that case, to play nice with
prettyconf, you must set one. But that would break the discoverability chain
that prettyconf encourages. So by setting this special default value, you will
allow prettyconf to keep the lookup going.

The :py:func:`get_args<prettyconf.loaders.get_args>` function converts the
argparse parser's values to a dict that ignores
:py:const:`NOT_SET<prettyconf.loaders.NOT_SET>` values.

.. versionchanged:: 4.0.0
    The ``configs`` attribute, a dict with the parsed arguments, was deprecated in
    3.2.0 and is now removed. Get the values from the loader instead.


.. _argparse: https://docs.python.org/3/library/argparse.html


RecursiveSearch
+++++++++++++++

.. autoclass:: prettyconf.loaders.RecursiveSearch

This loader tries to find ``.env`` or ``*.ini|*.cfg`` files and load them with
the :py:class:`EnvFile<prettyconf.loaders.EnvFile>` and
:py:class:`IniFile<prettyconf.loaders.IniFile>` loaders respectively. It will
start at the ``starting_path`` directory to look for configuration files.

Since the search looks for files by their extension, it may find files that belong
to other tools, like ``tox.ini`` or ``setup.cfg``. That's why this loader skips
files that can't be parsed or don't have a ``[settings]`` section, while
:py:class:`IniFile<prettyconf.loaders.IniFile>` raises an exception when you use
it directly.

.. warning::
    It is important to note that this loader uses the glob module internally to
    discover ``.env`` and ``*.ini|*.cfg`` files.  This could be problematic if
    the project includes many files that are unrelated, like a ``pytest.ini``
    file alongside a ``settings.ini``. An unexpected file could be found
    and be considered as the configuration to use.

Consider the following file structure:

.. code-block:: text

    project/
      settings.ini
      app/
        settings.py

When instantiating your
:py:class:`RecursiveSearch<prettyconf.loaders.RecursiveSearch>`, if you pass
``/absolute/path/to/project/app/`` as ``starting_path`` the loader will start
looking for configuration files at ``project/app``.

.. code-block:: python

    # Code example in project/app/settings.py
    import os

    from prettyconf import config
    from prettyconf.loaders import RecursiveSearch

    app_path = os.path.dirname(__file__)
    config.loaders = [RecursiveSearch(starting_path=app_path)]

By default, the loader will try to look for configuration files until it finds
valid configuration files **or** it reaches ``root_path``. The ``root_path`` is
set to the root directory ``/`` initially.

Consider the following file structure:

.. code-block:: text

    /projects/
      any_settings.ini
      project/
        app/
          settings.py

You can change this behaviour by setting any parent directory of the
``starting_path`` as the ``root_path`` when instantiating
:py:class:`RecursiveSearch<prettyconf.loaders.RecursiveSearch>`:

.. code-block:: python

    # Code example in project/app/settings.py
    import os

    from prettyconf import Configuration
    from prettyconf.loaders import RecursiveSearch

    app_path = os.path.dirname(__file__)
    project_path = os.path.realpath(os.path.join(app_path, '..'))
    rs = RecursiveSearch(starting_path=app_path, root_path=project_path)
    config = Configuration(loaders=[rs])

The example above will start looking for files at ``project/app/`` and will stop looking
for configuration files at ``project/``, actually never looking at ``any_settings.ini``
and no configuration being loaded at all.

The ``root_path`` must be a parent directory of ``starting_path``:

.. code-block:: python

    # Code example in project/app/settings.py
    from prettyconf.loaders import RecursiveSearch

    # /baz is not parent of /foo/bar, so this raises an InvalidPathError exception here
    rs = RecursiveSearch(starting_path="/foo/bar", root_path="/baz")


AwsParameterStore
+++++++++++++++++

.. autoclass:: prettyconf.loaders.AwsParameterStore

The ``AwsParameterStore`` loader gets configuration from the AWS Parameter Store,
part of AWS Systems Manager. If ``boto3`` can't reach the parameter store, because
of connectivity, unavailability or access permissions, ``config()`` raises the
exception it got from ``boto3``.
The loader respects parameter hierarchies, performing non-recursive discoveries.
The loader accepts AWS access secrets and region when instantiated, otherwise, it
will use system-wide defaults (if available). If you don't pass ``region_name``,
``boto3`` gets the region from the ``AWS_DEFAULT_REGION`` variable or from the AWS
configuration files, and raises ``NoRegionError`` if it can't find one.
The AWS parameter store supports three parameter types: ``String``, ``StringList`` 
and ``SecureString``. All types are read as strings, however, decryption of 
``SecureStrings`` is not handled by the loader.

.. code-block:: python

    from prettyconf import config
    from prettyconf.loaders import AwsParameterStore


    config.loaders = [AwsParameterStore(path='/api')]
    config('debug')  # will look for a parameter named "/api/debug" in the store

If you store your settings in AWS Secrets Manager, see :ref:`secrets-manager`.

.. versionchanged:: 3.1.0
    ``prettyconf`` used to skip this loader if it couldn't reach the parameter
    store, so an application with the wrong credentials would start with the ``default``
    of every setting and you wouldn't see any errors. If you also run your code
    without access to AWS, on a development machine for example, don't include
    this loader in ``config.loaders`` there.

.. versionchanged:: 4.0.0
    The default region used to be ``us-east-1``, even if you had another one in
    ``AWS_DEFAULT_REGION`` or in the AWS configuration files. This default was
    deprecated in 3.3.0. If you need this region, pass
    ``region_name='us-east-1'``.


SecretLoader
++++++++++++

The ``SecretLoader`` loader gets configuration from a secret stored in AWS Secrets
Manager, Google Secret Manager or Azure Key Vault. The secret must have a JSON
object with your settings, unless you choose another format.

.. code-block:: python

    from prettyconf import config
    from prettyconf.loaders import SecretLoader
    from prettyconf.secrets.google import GoogleSecret


    secret = GoogleSecret('projects/my-project/secrets/app/versions/latest')
    config.loaders = [SecretLoader(secret)]
    config('DEBUG')  # will look for a "DEBUG" key in the JSON object

See :ref:`secrets-manager` for the other providers and their options.

.. versionadded:: 4.1.0
