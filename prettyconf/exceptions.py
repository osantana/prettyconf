class ConfigurationError(Exception):
    pass


class InvalidConfigurationFileError(ConfigurationError):
    pass


class MissingSettingsSectionError(InvalidConfigurationFileError):
    pass


class SourceNotFoundError(ConfigurationError):
    pass


class InvalidPathError(ConfigurationError):
    pass


class UnknownConfigurationError(ConfigurationError):
    pass


class InvalidConfigurationError(ConfigurationError):
    pass
