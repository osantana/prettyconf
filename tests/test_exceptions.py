import pytest

from prettyconf import exceptions

REMOVED_NAMES = [
    'ConfigurationException',
    'InvalidConfigurationFile',
    'MissingSettingsSection',
    'InvalidPath',
    'UnknownConfiguration',
    'InvalidConfiguration',
]


@pytest.mark.parametrize('old_name', REMOVED_NAMES)
def test_names_deprecated_in_3_0_are_gone(old_name):
    assert not hasattr(exceptions, old_name)


def test_every_exception_is_a_configuration_error():
    for name in (
        'ConfigurationGroupError',
        'InvalidConfigurationError',
        'InvalidConfigurationFileError',
        'MissingSettingsSectionError',
        'InvalidPathError',
        'SourceNotFoundError',
        'UnknownConfigurationError',
    ):
        assert issubclass(getattr(exceptions, name), exceptions.ConfigurationError)
