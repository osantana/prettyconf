.. _compatibility:

Compatibility
-------------

Version 4.0 was the last release of ``prettyconf`` with breaking changes. If your
code works with 4.0, it will keep working with the next releases, and there are
no plans for a 5.0. This page explains what you can rely on.

What is public
~~~~~~~~~~~~~~

Everything described in this documentation is public: ``config``,
``Configuration``, ``collect_errors``, and all the casts, wrappers, loaders,
sources, formats, secrets and exceptions, with the arguments documented here. Their
names, arguments, default values and return types will not change.

Anything else can change in any release. That includes:

* ``prettyconf.parsers``, the module with the parser of ``.env`` files
* names starting with an underscore
* names that are not mentioned in this documentation, such as
  ``MAGIC_FRAME_DEPTH`` and ``RecursiveSearch.get_filenames``
* error messages and the output of ``repr()``

If you need to handle an error, catch the exception by its class (see
:doc:`exceptions`) instead of checking the message.

Type annotations can become more precise in a minor release. When that happens,
your type checker may complain about code that it used to accept, but the code
will run as before.

Deprecations
~~~~~~~~~~~~

When something gets a new name, the old one keeps working and emits a
``DeprecationWarning`` that tells you what to use instead. We used to remove
deprecated names in the next major release, and you can find the ones we removed
in 4.0 in the :doc:`changelog`. From now on we will keep them.

Python hides most of these warnings by default. To find the deprecated names that
your project uses, run it with the warnings turned into errors:

.. code-block:: sh

    python -W error::DeprecationWarning manage.py check

Upgrading to 4.0
~~~~~~~~~~~~~~~~

The last 3.x release emits a ``DeprecationWarning`` for almost everything that we
removed or changed in 4.0, so you can fix your code before upgrading. The only
exception is the support for Python 3.10, 3.11 and 3.12, which we dropped without
a warning.

#. Install the last 3.x release with ``pip install "prettyconf<4"``.
#. Run your project and its tests with the warnings turned into errors, as shown
   above, and fix the errors you get.
#. Install 4.0, using Python 3.13 or newer.

The :doc:`changelog` lists all the changes in 4.0 and how to update your code.

Fixes that change behaviour
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Sometimes a bug fix can affect an application that was working, for example when
prettyconf was hiding an error or did something different from what is documented.
We release these fixes in a minor version and list them as "Backward incompatible
changes" in the :doc:`changelog`, with instructions to update your code.

That was the case of ``IniFile`` in 3.1.0. It used to skip files that it could not
parse, and the application would start with the ``default`` of every setting. Now
it raises an ``InvalidConfigurationFileError`` exception.

Python versions
~~~~~~~~~~~~~~~

``prettyconf`` 4.0 requires Python 3.13 or newer. From now on, we will only drop
support for a Python version after it reaches its end of life, and we can do that
in a minor release.

If you are using an older Python version, ``pip`` and ``uv`` will install the last
``prettyconf`` release that supports it.
