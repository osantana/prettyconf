Casts
-----

Builtin Casts
~~~~~~~~~~~~~

Configuration values usually come as text, and casts convert this text into the
values that your code needs. The following casts convert it into a Python type:

#. ``config.boolean`` - converts values like ``On|Off``, ``1|0``, ``yes|no``,
   ``true|false``, ``t|f`` into booleans.
#. ``config.int`` - converts the value into an integer.
#. ``config.float`` - converts the value into a float.
#. ``config.decimal`` - converts the value into a ``decimal.Decimal``, keeping
   the digits as written (``"0.10"`` stays ``Decimal("0.10")``).
#. ``config.path`` - converts the value into a ``pathlib.Path``.
#. ``config.timedelta`` - converts a duration like ``30``, ``500ms`` or
   ``1h30m`` into a ``datetime.timedelta``, see :ref:`timedelta`.
#. ``config.url`` - splits a URL into its parts and checks that it has a
   scheme, see :ref:`url`.
#. ``config.enum`` - converts the name or the value of a member into that
   member of an ``Enum``, see :ref:`enum`.

You can also read values written in a specific format:

#. ``config.list`` - reads comma separated values into a list.
#. ``config.tuple`` - reads comma separated values into a tuple.
#. ``config.json`` - reads a JSON document and returns its content, usually a
   ``dict`` or a ``list``.
#. ``config.eval`` - safely evaluate strings with Python literals to Python
   objects (alias to Python's ``ast.literal_eval``).

And there is a cast to decode files:

#. ``config.base64`` - decodes a whole file encoded as a single base64
   string, see :ref:`base64`.

You can also convert the content of lists, tuples and base64 strings by putting
another cast between brackets. For example, ``config.list[config.int]`` returns a
list of integers, and ``config.base64[config.json]`` decodes the value and then
reads it as JSON. Without the brackets, ``config.list`` and ``config.tuple``
return strings and ``config.base64`` returns ``bytes``.

If you expect a specific type of JSON document, put ``dict`` or ``list`` between
the brackets of ``config.json``. For example, ``config.json[dict]`` raises
``InvalidConfigurationError`` if the document is a list, a string or ``null``, and
type checkers will know that you have a ``dict[str, Any]`` instead of ``Any``.
``prettyconf`` only checks the type of the document and does not validate its keys
and values.

.. code-block:: python

    LIMITS = config("LIMITS", cast=config.json[dict])   # dict[str, Any]
    HOSTS = config("HOSTS", cast=config.json[list])     # list[Any]

.. versionadded:: 4.0.0
    Support for ``config.json[dict]`` and ``config.json[list]``.

There is also ``config.option``, which uses the value to choose one of the
options you give:

.. code-block:: python

    from prettyconf import config

    environments = {
        "production": ("spam", "eggs"),
        "local": ("spam", "eggs", "test"),
    }

    # Will return a tuple with ("spam", "eggs") when
    # ENVIRONMENT is undefined or defined with `production`
    # and a tuple with ("spam", "eggs", "test") when
    # ENVIRONMENT is set with `local`.
    MODULES = config("ENVIRONMENT",
                     default="production",
                     cast=config.option(environments))


.. _limits:

Limits
~~~~~~

You can set a ``minimum`` and a ``maximum`` for numbers and durations. To do
that, create an instance of the cast instead of using the ``config.int``
shortcut:

.. code-block:: python

    import datetime

    from prettyconf import config
    from prettyconf.casts import Float, Integer, Timedelta

    PORT = config("PORT", default=8000, cast=Integer(minimum=1, maximum=65535))
    SAMPLE_RATE = config("SAMPLE_RATE", default=1, cast=Float(minimum=0, maximum=1))
    TIMEOUT = config("TIMEOUT", default=30, cast=Timedelta(maximum=datetime.timedelta(minutes=5)))

The limits are inclusive, and you can set only one of them if you want. They are
available in ``Integer``, ``Float``, ``Decimal`` and ``Timedelta``. If the value
is outside the limits, the cast raises ``InvalidConfigurationError`` with the
limit in the message:

.. code-block:: text

    Configuration 'PORT' is invalid: Value must be at most 65535

You can also use these casts between brackets. For example, to read a list of
ports, use ``config.list[Integer(minimum=1, maximum=65535)]``.

.. versionadded:: 3.1.0


.. _enum:

Settings with a fixed set of values
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If a setting only accepts a few values, you can declare them in an ``Enum`` and
use ``config.enum``:

.. code-block:: python

    import enum

    from prettyconf import config


    class LogLevel(enum.Enum):
        DEBUG = "debug"
        INFO = "info"


    LOG_LEVEL = config("LOG_LEVEL", default="info", cast=config.enum(LogLevel))

You can set the variable with the name of a member (``LOG_LEVEL=DEBUG``) or with
its value (``LOG_LEVEL=debug``). ``prettyconf`` looks for a name first and then
for a value. The comparison is case sensitive, so you can't use ``Debug`` in this
example. If the cast doesn't find the member, it raises
``InvalidConfigurationError`` with a list of the valid names:

.. code-block:: text

    Configuration 'LOG_LEVEL' is invalid: Value is not one of the valid options: DEBUG, INFO

Type checkers infer the type of ``LOG_LEVEL`` as ``LogLevel``.

.. versionadded:: 3.1.0


.. _timedelta:

Durations
~~~~~~~~~

Use ``config.timedelta`` for timeouts, intervals and expiration times. It returns
a ``datetime.timedelta``:

.. code-block:: python

    from prettyconf import config

    TIMEOUT = config("TIMEOUT", default=30, cast=config.timedelta)

If you write a number without a unit, the cast reads it as seconds. You can also
use one of the units below, or combine some of them:

========== ======================
value      result
========== ======================
``30``     30 seconds
``1.5``    1.5 seconds
``500ms``  500 milliseconds
``30s``    30 seconds
``5m``     5 minutes
``2h``     2 hours
``7d``     7 days
``1h30m``  1 hour and 30 minutes
========== ======================

Write the units in lower case and don't use spaces: the cast accepts ``1h30m`` but
raises ``InvalidConfigurationError`` for ``1h 30m``. It doesn't accept negative
durations either.

.. versionadded:: 3.1.0


.. _url:

URLs
~~~~

``config.url`` parses the value with ``urlsplit``, from Python's
``urllib.parse``, and returns its result. It also checks if the URL is complete,
with a scheme, ``://`` and something after it, and if the port is a valid number
when there is one:

.. code-block:: python

    from prettyconf import config

    API = config("API_URL", cast=config.url)

    API.scheme        # "https"
    API.hostname      # "api.example.com"
    API.port          # None, or an int
    API.path          # "/v1"

The cast raises ``InvalidConfigurationError`` if you forget the scheme, as in
``localhost:8000`` or ``example.com/path``, because ``urlsplit`` can't find the
host without it.

If your URL includes a password, which is common with databases, you will see it
when you print the result. To avoid that, use ``wrapper=config.secret``:

.. code-block:: python

    DATABASE = config("DATABASE_URL", cast=config.url, wrapper=config.secret)

    DATABASE.reveal().password

.. versionadded:: 3.1.0


.. _base64:

Encoding a whole file in one variable
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Some credentials come as files, like a Google service account ``.json`` or an
Apple ``.p8`` signing key, and it is hard to put a file with many lines in an
environment variable. An alternative is to encode the whole file as a base64
string and use ``config.base64`` to decode it:

.. code-block:: sh

    # generate the value, without line wrapping
    $ base64 -w0 service-account.json      # GNU coreutils
    $ base64 -i service-account.json | tr -d '\n'   # macOS

.. code-block:: python

    from prettyconf import config

    CREDENTIALS = config("GOOGLE_CREDENTIALS", cast=config.base64)  # bytes

The cast returns ``bytes``. If you need a ``str``, pass the encoding of the
file:

.. code-block:: python

    from prettyconf.casts import Base64

    SIGNING_KEY = config("APPLE_SIGNING_KEY", cast=Base64("utf-8"))  # str

If there is a cast for the format of the file, like ``config.json``, put it
between brackets. It will receive the content of the file decoded as UTF-8, or
with the encoding you passed to ``Base64``:

.. code-block:: python

    CREDENTIALS = config(
        "GOOGLE_CREDENTIALS",
        cast=config.base64[config.json],
        wrapper=config.secret,
    )

    CREDENTIALS.reveal()["client_email"]

Some versions of the ``base64`` command break the output into several lines. You
don't need to fix that because the cast removes whitespace and line breaks before
decoding the value. If the value is not valid base64, the cast raises
``InvalidConfigurationError``. Like in the other casts, the error message doesn't
include the value, so your key will not end up in the logs.

.. versionadded:: 3.0.0

.. versionchanged:: 3.1.0
    ``config.base64`` accepts another cast between brackets.


Custom casts
~~~~~~~~~~~~

To write your own cast, create a class that inherits from ``AbstractCast``, with
the type it returns between brackets, and implement the ``__call__`` method. Then
pass an instance of this class to ``config()``:

.. code-block:: python

   from prettyconf import config
   from prettyconf.casts import AbstractCast
   from prettyconf.exceptions import InvalidConfigurationError


   class Percentage(AbstractCast[float]):
       def __call__(self, value) -> float:
           number = config.float(value)
           if not 0 <= number <= 100:
               raise InvalidConfigurationError("Value is not between 0 and 100")

           return number / 100


   DISCOUNT = config("DISCOUNT", default="10", cast=Percentage())

Type checkers and IDEs will know that ``DISCOUNT`` is a ``float`` because the
class inherits from ``AbstractCast[float]``. See :ref:`type-checking`.

If the value is wrong, raise ``InvalidConfigurationError`` with the reason, but
don't include the value in the message because it may be a secret. ``prettyconf``
adds the name of the variable for you.

.. versionchanged:: 4.0.0
    Casts must be instances of ``AbstractCast``. Passing ``int``, ``bool`` or a
    plain function was deprecated in 3.1.0 and now raises ``TypeError``. Native
    types don't work well as casts because ``bool("false")`` returns ``True`` and
    ``list("a,b")`` returns ``["a", ",", "b"]``. Use ``config.int``,
    ``config.boolean`` or ``config.list`` instead, or write your own cast. This
    also applies to the casts between the brackets of ``config.list[...]``,
    ``config.tuple[...]`` and ``config.base64[...]``.


Useful third-parties casts
~~~~~~~~~~~~~~~~~~~~~~~~~~

Django is a popular python web framework that imposes some structure on the way
its settings are configured. Here are a few 3rd party casts that help you adapt
strings into that inner structures:

* `dj-database-url`_ - Parses URLs like ``mysql://user:pass@server/db`` into
  Django ``DATABASES`` configuration format.
* `django-cache-url`_ - Parses URLs like ``memcached://server:port/prefix``
  into Django ``CACHES`` configuration format.
* `dj-email-url`_ - Parses URLs like
  ``smtp://user@domain.com:pass@smtp.example.com:465/?ssl=True`` with
  parameters used in Django ``EMAIL_*`` configurations.
* `dj-admins-setting`_ - Parses emails lists for the ``ADMINS`` configuration.

These libraries provide plain functions, so you need to write a small cast to use
them:

.. code-block:: python

    import dj_database_url
    from prettyconf import config
    from prettyconf.casts import AbstractCast


    class DatabaseURL(AbstractCast[dict]):
        def __call__(self, value) -> dict:
            return dj_database_url.parse(value)


    DATABASES = {"default": config("DATABASE_URL", cast=DatabaseURL())}

Frameworks that do not impose a settings structure, like Flask_ and FastAPI_,
usually need nothing more than the builtin casts:

.. code-block:: python

    # FastAPI application module
    from fastapi import FastAPI
    from prettyconf import config

    app = FastAPI(
        debug=config("DEBUG", default=False, cast=config.boolean),
        title=config("APP_TITLE", default="My API"),
    )

.. _`Flask`: https://flask.palletsprojects.com/
.. _`FastAPI`: https://fastapi.tiangolo.com/


.. _dj-database-url: https://github.com/jazzband/dj-database-url
.. _django-cache-url: https://github.com/ghickman/django-cache-url
.. _dj-email-url: https://github.com/migonzalvar/dj-email-url
.. _dj-admins-setting: https://github.com/hernantz/dj-admins-setting
