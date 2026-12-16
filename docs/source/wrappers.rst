Wrappers
--------

You can pass a ``wrapper`` to ``config()``. ``prettyconf`` calls it with the value
returned by the cast, and ``config()`` returns the result:

.. code-block:: python

    from prettyconf import config

    value = config("NAME", cast=some_cast, wrapper=some_wrapper)
    # the same as some_wrapper(some_cast(raw_value))

If the variable is not set and you passed a ``default``, ``prettyconf`` also calls
the cast and the wrapper with it.


.. _secret:

Keeping secrets out of logs
~~~~~~~~~~~~~~~~~~~~~~~~~~~

It is easy to leak a password or an API key by accident when you print your
settings or write them to a log. To avoid that, use the ``config.secret`` wrapper
for these settings. It returns a ``SecretValue``, which is printed as ``***``, and
you need to call ``reveal()`` to get the real value:

.. code-block:: python

    from prettyconf import config

    API_KEY = config("API_KEY", wrapper=config.secret)
    PIN = config("PIN", cast=config.int, wrapper=config.secret)
    CREDENTIALS = config("GOOGLE_CREDENTIALS", cast=config.base64, wrapper=config.secret)

    print(API_KEY)            # ***
    repr(API_KEY)             # SecretValue(***)
    API_KEY.reveal()          # the key, a str
    PIN.reveal()              # an int
    CREDENTIALS.reveal()      # bytes

You can't use a ``SecretValue`` as if it were a string. Python raises ``TypeError``
if you pass it to ``json.dumps`` or concatenate it with a string, and you always
get ``False`` if you compare it with a plain value. If you need to pass the secret
to a library, call ``reveal()``:

.. code-block:: python

    server.login(EMAIL_USER, EMAIL_PASSWORD.reveal())    # smtplib

Type checkers know the type of the value inside it. In the example above, ``PIN``
is a ``SecretValue[int]`` and ``PIN.reveal()`` returns an ``int``.


Writing a wrapper
~~~~~~~~~~~~~~~~~

A wrapper is any callable that takes the value and returns something:

.. code-block:: python

    from pathlib import Path

    DATA_DIR = config("DATA_DIR", wrapper=Path)   # a Path

.. versionadded:: 3.1.0
