Usage
-----

You can import and use ``prettyconf`` in your Python code:

.. code-block:: python

    from prettyconf import config

    MY_CONFIG = config("PROJECT_MY_CONFIG")

If ``PROJECT_MY_CONFIG`` is not defined in an environment variable or in a
``.env`` (or ``*.cfg``) file, ``prettyconf`` will raise an
``UnknownConfigurationError`` exception.

In these cases you could define a default configuration value:

.. code-block:: python

    MY_CONFIG = config("PROJECT_MY_CONFIG", default="default value")

.. warning:: ``prettyconf`` looks for configuration files on the filesystem, so
   it will not find files packed inside an archive, such as a zipapp or a
   wheel that is never unpacked.

You can also use the ``cast`` argument to convert a string value into
a specific value type:

.. code-block:: python

    DEBUG = config("DEBUG", default=False, cast=config.boolean)

The ``boolean`` cast converts string values like ``On|Off``, ``1|0``,
``yes|no``, ``true|False`` into Python boolean ``True`` or ``False``.

.. seealso::
    Find out more about other casts or how to write
    your own at :doc:`Casts<casts>`.


.. _type-checking:

Type checking
~~~~~~~~~~~~~

``prettyconf`` ships a ``py.typed`` marker, and ``config()`` infers its return
type from the ``cast`` you pass, so a type checker knows what each setting is:

.. code-block:: python

    NAME = config("NAME")                                  # str
    TIMEOUT = config("TIMEOUT", default=None)              # str | None
    DEBUG = config("DEBUG", default=False, cast=config.boolean)  # bool
    HOSTS = config("HOSTS", cast=config.list)              # list[str]
    PORTS = config("PORTS", cast=config.list[config.int])  # list[int]
    PORT = config("PORT", cast=config.int)                 # int
    WORKERS = config("WORKERS", config.int)                # int, cast given by position

This also works with the casts you write. If you don't pass a ``cast``, the type
is ``str``, or ``str | T`` if you pass a ``default`` of type ``T``.

.. versionadded:: 3.0.0


Namespaces
~~~~~~~~~~

Settings for the same service often share a prefix, like ``AUTH0_DOMAIN`` and
``AUTH0_TOKEN``. Index ``config`` with that prefix to get a configuration that
adds it to every name:

.. code-block:: python

    from prettyconf import config

    auth0 = config["AUTH0_"]

    AUTH0_DOMAIN = auth0("DOMAIN")                          # reads AUTH0_DOMAIN
    AUTH0_TOKEN = auth0("TOKEN", wrapper=config.secret)     # reads AUTH0_TOKEN
    AUTH0_RETRIES = auth0("RETRIES", default="3", cast=config.int)

Don't forget the separator at the end of the prefix, because ``prettyconf`` will
not add it for you: ``config["AUTH0"]("DOMAIN")`` would read ``AUTH0DOMAIN``.

A namespace accepts the same arguments as ``config()`` and uses the same loaders,
and error messages show the full name of the variable. You can also create a
namespace inside another one. For example, ``config["AUTH0_"]["API_"]("TOKEN")``
reads ``AUTH0_API_TOKEN``.

If you need to replace ``config.loaders``, do it before creating the namespace,
because it keeps the loaders that ``config`` had at that moment.

.. versionadded:: 3.1.0


.. _collect-errors:

Reporting every error at once
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``config()`` raises an exception at the first setting that is missing or invalid.
When you are setting up a project or deploying it to a new environment, that means
fixing one variable, running it again and finding out about the next one. Use
``collect_errors()`` to get all of them in a single run:

.. code-block:: python

    from prettyconf import collect_errors, config

    with collect_errors():
        DATABASE_URL = config("DATABASE_URL")
        SECRET_KEY = config("SECRET_KEY", wrapper=config.secret)
        WORKERS = config("WORKERS", cast=config.int)

If there are errors, ``prettyconf`` raises a ``ConfigurationGroupError`` at the end
of the block, with this message:

.. code-block:: text

    Missing or invalid settings:
    - Configuration 'DATABASE_URL' not found
    - Configuration 'SECRET_KEY' not found
    - Configuration 'WORKERS' is invalid: Value is not a valid integer

It works with every ``Configuration`` you use inside the block, including
namespaces, and with the modules imported there. In a Django project you can keep
the settings file as it is, rename it to ``base.py`` and import it from the
``__init__.py`` of a ``settings`` package:

.. code-block:: python

    # project/settings/__init__.py
    from prettyconf import collect_errors

    with collect_errors():
        from .base import *

Remember that ``base.py`` is now one directory deeper, so update ``BASE_DIR`` if it
is calculated from ``__file__``.

Inside the block, ``config()`` returns ``None`` for a setting with an error and the
code after it continues to run. If that code can't handle a ``None``, its exception
ends the block. You will get the errors found so far, with a note saying that there
may be others, and the original exception as the cause. To avoid that, use a cast to
convert the value instead of passing the result of ``config()`` to a function:

.. code-block:: python

    # Stops here if DATABASE_URL is missing
    DATABASES = {"default": dj_database_url.parse(config("DATABASE_URL"))}

    # Continues to the next setting
    DATABASES = {"default": config("DATABASE_URL", cast=DatabaseURL())}

You can find the code of ``DatabaseURL`` at :doc:`Casts<casts>`.

If your settings file has a ``try`` statement to handle an
``UnknownConfigurationError``, it will not work inside the block. ``config()``
returns ``None`` there instead of raising the exception, and the setting appears in
the list of errors. Use the ``default`` argument for the settings that are optional.

``collect_errors()`` only collects missing settings and values rejected by a cast. If
a loader fails, for example because AWS rejected your credentials, ``config()``
raises the exception immediately, since the next settings would probably fail for the
same reason. If there were errors before it, you will get them in a
``ConfigurationGroupError`` with the failure of the loader as the cause.

If you start a thread inside the block and call ``config()`` in it, you will get an
exception at the first error, as usual.

.. versionadded:: 4.2.0


Configuration files discovery
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

By default library will use the directory of the file where ``config()`` was
called as the start directory to look for configuration files. Consider the
following file structure:

.. code-block:: text

    project/
      settings.ini
      app/
        settings.py

If you call ``config()`` from ``project/app/settings.py`` the library will
start looking for configuration files at ``project/app`` until it finds
``.env|*.ini|*.cfg`` files.

.. seealso::
    This behavior is described more deeply on the
    :py:class:`RecursiveSearch<prettyconf.loaders.RecursiveSearch>` loader.
    :doc:`Loaders<loaders>` will help you customize how configuration
    discovery works. Find out more at :ref:`discovery-customization`.
