Exceptions
----------

When there is a problem with a setting or with a configuration file, ``prettyconf``
raises one of the exceptions in ``prettyconf.exceptions``. They all inherit from
``ConfigurationError``, so a single ``except`` clause is enough to catch them:

.. code-block:: python

    from prettyconf import config
    from prettyconf.exceptions import ConfigurationError

    try:
        DEBUG = config("DEBUG", cast=config.boolean)
    except ConfigurationError:
        DEBUG = False

This clause doesn't catch mistakes in your code or in your installation. If you pass
a cast that isn't an ``AbstractCast``, ``config()`` raises a ``TypeError``, and if you
use a loader without installing its optional feature, you get a ``RuntimeError``. It
doesn't catch the exceptions of the client libraries either, like the one ``boto3``
raises when AWS rejects your credentials.

When a cast rejects a value, the error message doesn't include it, because it may
be a password or a private key and exceptions usually end up in the logs. You
will only see the name of the configuration and the reason for the error:

.. code-block:: text

    prettyconf.exceptions.InvalidConfigurationError: Configuration 'API_KEY' is
    invalid: Value is not a valid base64 encoded file

Do the same if you write your own casts. Raise ``InvalidConfigurationError`` with
the reason, without the value, and ``prettyconf`` will add the name of the
variable.

The hierarchy is:

* ``ConfigurationError``

  * ``InvalidConfigurationError`` - a cast could not convert the value.
  * ``InvalidPathError`` - you created a
    :py:class:`RecursiveSearch<prettyconf.loaders.RecursiveSearch>` with a
    ``starting_path`` that is not inside its ``root_path``.
  * ``UnknownConfigurationError`` - ``prettyconf`` could not find the variable in
    any loader and you didn't pass a ``default``.
  * ``SourceNotFoundError`` - the place a source reads from does not exist.
    ``prettyconf`` handles it by skipping the loader, so you only need this
    exception to write your own source. See :ref:`writing-loaders`.
  * ``InvalidConfigurationFileError`` - ``prettyconf`` found a configuration file
    but could not read it.

    * ``MissingSettingsSectionError`` - ``prettyconf`` could not find the
      ``[settings]`` section in an ``.ini``/``.cfg`` file.

  * ``ConfigurationGroupError`` - there were missing or invalid settings in a
    ``collect_errors()`` block. See :ref:`collect-errors`.

``ConfigurationGroupError`` is also an ``ExceptionGroup``. The exception of each
setting is in its ``exceptions`` attribute, and you can handle them by type with
``except*``:

.. code-block:: python

    try:
        with collect_errors():
            from .base import *
    except* UnknownConfigurationError as group:
        print(f"{len(group.exceptions)} settings are missing")

.. versionchanged:: 3.0.0
    These exceptions were renamed and now have an ``Error`` suffix. The old names
    (``ConfigurationException``, ``InvalidConfiguration``, ``InvalidPath``,
    ``UnknownConfiguration``, ``InvalidConfigurationFile`` and
    ``MissingSettingsSection``) were deprecated.

.. versionchanged:: 4.0.0
    The old names were removed. Use the ones with the ``Error`` suffix.

.. versionadded:: 4.2.0
    ``ConfigurationGroupError``.
