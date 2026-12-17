FAQ
---

Why not use environment variables directly?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

There is a common pattern to read configurations in environment variable that
look similar to the code below:

.. code-block:: python

    if os.environ.get("DEBUG", False):
        print(True)
    else:
        print(False)

But this code has some issues:

#. If *envvar* ``DEBUG=False`` this code will print ``True`` because
   ``os.environ.get("DEBUG", False)`` will return the string `'False'` instead
   of a boolean `False`. And a non-empty string has a ``True`` boolean value.
#. We can't (dis|en)able debug with *envvars* ``DEBUG=yes|no``, ``DEBUG=1|0``,
   ``DEBUG=True|False``.
#. If we want to use this configuration during development we need to define
   this *envvar* all the time. We can't define this setting in a configuration
   file that will be used if `DEBUG` *envvar* is not defined.


Is prettyconf tied to Django_, Flask_ or FastAPI_?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

No, prettyconf was designed to be framework agnostic, be it for the web or cli
applications. You call ``config()`` the same way in any of them.

.. _`Django`: https://www.djangoproject.com/
.. _`Flask`: https://flask.palletsprojects.com/
.. _`FastAPI`: https://fastapi.tiangolo.com/


What is the difference between prettyconf and python-decouple_?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

There is no substantial difference between both libraries. ``prettyconf`` is
highly inspired by ``python-decouple`` and provides almost the same API.

The implementation of ``prettyconf`` is more extensible and flexible to make
behaviour configurations easier.

You can use any of them. Both are good libraries and provide a similar set of
features.

.. _`python-decouple`: https://github.com/henriquebastos/python-decouple


Why you created a library similar to python-decouple instead of use it?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

I made some_ contributions_ for python-decouple_ previously, but I needed
to change its behaviour as described above and this change is backward
incompatible, so, it could break software that relies on the old behaviour.
Besides that it's hard to make this change on ``python-decouple`` due to
the way it's implemented.

See the lookup order of configurations below

+---------------+------------------+------------------------+-------------------------+
| Lookup Order  | prettyconf       | python-decouple (<3.0) | python-decouple (>=3.0) |
+===============+==================+========================+=========================+
| 1             | ENVVAR           | .env                   | ENVVAR                  |
+---------------+------------------+------------------------+-------------------------+
| 2             | .env             | settings.ini           | .env                    |
+---------------+------------------+------------------------+-------------------------+
| 3             | \*.cfg or \*.ini | ENVVAR                 | settings.ini            |
+---------------+------------------+------------------------+-------------------------+

.. _some: https://github.com/henriquebastos/python-decouple/pull/4
.. _contributions: https://github.com/henriquebastos/python-decouple/pull/5


How does prettyconf compare to python-dotenv_?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

python-dotenv_ reads the key, value pair from .env file and adds them to
environment variable. It is good for some tools that simply proxy the env to
some other process, like docker-compose_ or pipenv_.

On the other hand, prettyconf does not populate the ``os.environ`` dictionary,
because it is designed to discover configuration from different sources, the
environment being just one of them.

.. _`python-dotenv`: https://github.com/theskumar/python-dotenv
.. _`pipenv`: https://pipenv.pypa.io/en/latest/shell.html#automatic-loading-of-env
.. _`docker-compose`: https://docs.docker.com/compose/how-tos/environment-variables/


How does prettyconf compare to pydantic-settings_?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

With pydantic-settings_ you declare your settings in a class, using attributes
with type annotations. When you create an instance of this class, pydantic_ reads
and validates all the settings at once. If two of them are wrong, you will see
both in the same error.

With prettyconf you call ``config()`` for each setting and get its value right
away. You don't need to declare a class, so it is easy to use in a Django
``settings.py`` or in any module with constants. By default ``config()`` raises an
exception for the first wrong setting, and you only find out about the next one
after fixing it. To see all of them in the same error, put the calls inside a
``collect_errors()`` block. See :ref:`collect-errors`.

+----------------+----------------------------------+-------------------------------------+
|                | prettyconf                       | pydantic-settings                   |
+================+==================================+=====================================+
| Declaration    | one ``config()`` call per        | a class with annotated attributes   |
|                | setting                          |                                     |
+----------------+----------------------------------+-------------------------------------+
| Validation     | when each call runs, stops at    | when the class is instantiated,     |
|                | the first error, or reports all  | reports every error                 |
|                | of them with                     |                                     |
|                | ``collect_errors()``             |                                     |
+----------------+----------------------------------+-------------------------------------+
| Types          | ``cast=config.int``, see         | the annotation of the attribute     |
|                | :doc:`casts`                     |                                     |
+----------------+----------------------------------+-------------------------------------+
| Secrets        | ``wrapper=config.secret``, see   | ``SecretStr`` and ``Secret[T]``     |
|                | :doc:`wrappers`                  |                                     |
+----------------+----------------------------------+-------------------------------------+
| Prefixes       | ``config["AUTH0_"]``             | ``env_prefix``                      |
+----------------+----------------------------------+-------------------------------------+
| ``.env`` file  | found by walking up from the     | the path given in ``env_file``      |
|                | file that called ``config()``    |                                     |
+----------------+----------------------------------+-------------------------------------+
| Dependencies   | none                             | pydantic, python-dotenv,            |
|                |                                  | typing-extensions and               |
|                |                                  | typing-inspection                   |
+----------------+----------------------------------+-------------------------------------+

Both libraries can read environment variables, ``.env``, JSON and TOML files,
directories with one file per secret, command line arguments and the secret
managers of AWS, Azure and Google Cloud. pydantic-settings also supports YAML
files, while prettyconf supports ``.ini`` files and the AWS Parameter Store. If
you need to read your settings from somewhere else, you can write your own source
for prettyconf. See :ref:`writing-loaders`.

If your project already uses pydantic, like every FastAPI_ project does,
pydantic-settings is a good choice because you will have most of its dependencies
installed and will get all your settings in a single validated object. If you
don't use pydantic, prettyconf gives you typed settings and a wrapper to keep
secrets out of your logs without installing any other package.

.. _`pydantic-settings`: https://docs.pydantic.dev/latest/concepts/pydantic_settings/
.. _`pydantic`: https://docs.pydantic.dev/
