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


class ConfigurationGroupError(ExceptionGroup, ConfigurationError):
    def __str__(self):
        return '\n- '.join([f'{self.message}:', *(str(error) for error in self.exceptions)])

    def derive(self, excs):
        return ConfigurationGroupError(self.message, excs)
