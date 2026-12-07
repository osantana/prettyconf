.. _compatibility:

Compatibility
-------------

4.0 is the last release of ``prettyconf`` that breaks compatibility. Code that
works with 4.0 keeps working with the releases that come after it, and there is
no plan for a 5.0. This page says what that promise covers.

What is public
~~~~~~~~~~~~~~

The promise covers what this documentation describes: ``config`` and
``Configuration``, and the casts, wrappers, loaders, sources, formats and
exceptions shown in these pages, with the arguments they are shown with. Their
names, their arguments, their defaults and the type of what they return do not
change.

The rest can change in any release:

* ``prettyconf.parsers``, which holds the parser of ``.env`` files
* names that start with an underscore
* names these pages do not mention, such as ``MAGIC_FRAME_DEPTH`` and
  ``RecursiveSearch.get_filenames``
* the text of an error message and what ``repr`` returns

Catch an exception by its class, see :doc:`exceptions`, and do not compare its
message.

Type annotations can get more precise in a minor release. ``config.json`` used
to tell a type checker nothing, and ``config.json[dict]`` now tells it the
value is a ``dict``. A change like that can make a type checker report code it
used to accept, while the code runs as before.

Deprecations
~~~~~~~~~~~~

A name that gets a replacement keeps working. It emits a ``DeprecationWarning``
that says what to use, and it is not removed. Until 4.0 a deprecated name was
removed in the next major release, which is how 4.0 removed the ones listed in
the :doc:`changelog`.

Python hides these warnings outside of tests. To find the deprecated names your
settings use, run them with the warnings turned into errors:

.. code-block:: sh

    python -W error::DeprecationWarning manage.py check

Upgrading to 4.0
~~~~~~~~~~~~~~~~

What 4.0 removes or changes was announced by a ``DeprecationWarning`` in 3.x,
apart from the end of support for Python 3.10, 3.11 and 3.12. So the upgrade
has two steps:

#. Install the last 3.x release, with ``pip install "prettyconf<4"``. Run your
   settings and your tests with the warnings turned into errors, as shown
   above, and fix what is reported.
#. Install 4.0, on Python 3.13 or newer.

The :doc:`changelog` lists each change of 4.0 with what to use in its place.

Fixes that change behaviour
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Sometimes the code does what the documentation says it does not, or hides an
error. Fixing that changes what a working application sees, so the fix is
listed under "Backward incompatible changes" in the :doc:`changelog`, with what
to do about it. It comes in a minor release.

3.1.0 has an example. ``IniFile`` used to skip a file it could not parse, and
the application started with the ``default`` of every setting. It now raises
``InvalidConfigurationFileError``.

Python versions
~~~~~~~~~~~~~~~

4.0 supports Python 3.13 and newer. From here on, support for a Python version
ends in a minor release, after that version reaches its end of life.

That does not break an installation. ``pip`` and ``uv`` read the Python
versions each release supports, and keep installing the last release that
supports the Python you run.
