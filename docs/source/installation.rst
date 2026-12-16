Requirements
------------

* Python 3.13+


Installation
------------

First you need to install ``prettyconf`` library:

.. code-block:: sh

    pip install prettyconf

To read settings from a cloud provider you also need its client library. Install
``prettyconf`` with the optional feature of the provider you use:

.. code-block:: sh

    pip install prettyconf[aws]     # AwsParameterStore and AwsSecret
    pip install prettyconf[google]  # GoogleSecret
    pip install prettyconf[azure]   # AzureSecret

See :ref:`secrets-manager` to learn how to use them.
