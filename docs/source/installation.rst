Requirements
------------

* Python 3.13+


Installation
------------

First you need to install ``prettyconf`` library:

.. code-block:: sh

    pip install prettyconf

The ``AwsParameterStore`` loader and the ``SecretsManagerSource`` source depend on
the ``boto3`` package. If you need one of them, install ``prettyconf`` with the
optional feature ``aws``:

.. code-block:: sh

    pip install prettyconf[aws]
