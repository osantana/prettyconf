import base64
import textwrap
import types

import pytest

from prettyconf import config
from prettyconf.casts import JSON, AbstractCast, Base64, Boolean, Float, Integer, List, Option, Tuple
from prettyconf.exceptions import InvalidConfigurationError

PRIVATE_KEY = textwrap.dedent("""\
    -----BEGIN PRIVATE KEY-----
    MIGTAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBHkwdwIBAQQg
    -----END PRIVATE KEY-----
    """)


@pytest.mark.parametrize(
    ('value', 'result'),
    [
        (1, True),
        ('1', True),
        ('true', True),
        ('True', True),
        ('TrUE', True),
        ('TRUE', True),
        ('yes', True),
        ('YES', True),
        ('Yes', True),
        ('on', True),
        ('ON', True),
        ('On', True),
        ('t', True),
        (True, True),
        (0, False),
        ('0', False),
        ('false', False),
        ('False', False),
        ('FalSE', False),
        ('FALSE', False),
        ('no', False),
        ('No', False),
        ('NO', False),
        ('nO', False),
        ('off', False),
        ('Off', False),
        ('OFF', False),
        ('OfF', False),
        ('f', False),
        (False, False),
    ],
)
def test_basic_boolean_cast_values(value, result):
    boolean = Boolean()
    assert boolean(value) is result


def test_more_valid_boolean_values():
    boolean = Boolean({'enabled': True, 'disabled': False})

    assert boolean('enabled')
    assert boolean('yes')
    assert not boolean('disabled')
    assert not boolean('no')


@pytest.mark.parametrize(
    'values',
    [
        types.MappingProxyType({'enabled': True, 'disabled': False}),
        [('enabled', True), ('disabled', False)],
        (('enabled', True), ('disabled', False)),
    ],
)
def test_more_valid_boolean_values_in_anything_a_dict_is_built_from(values):
    boolean = Boolean(values)

    assert boolean('enabled')
    assert boolean('yes')
    assert not boolean('disabled')
    assert not boolean('no')


@pytest.mark.parametrize('values', [None, {}, []])
def test_boolean_cast_without_more_values_keeps_the_default_ones(values):
    assert Boolean(values).values == Boolean.default_values


@pytest.mark.parametrize('values', [42, ['enabled'], 'enabled'])
def test_fail_boolean_values_that_a_dict_cannot_be_built_from(values):
    with pytest.raises((TypeError, ValueError)):
        Boolean(values)


def test_custom_boolean_values_do_not_leak_into_other_instances():
    Boolean({'enabled': True})

    assert 'enabled' not in Boolean.default_values
    assert 'enabled' not in Boolean().values


def test_fail_invalid_boolean_cast():
    boolean = Boolean()

    with pytest.raises(InvalidConfigurationError):
        boolean(42)


def test_basic_list_cast():
    list_cast = List()

    assert list_cast('foo,bar') == ['foo', 'bar']
    assert list_cast('foo, bar') == ['foo', 'bar']
    assert list_cast(' foo , bar ') == ['foo', 'bar']
    assert list_cast(' foo ,, bar ') == ['foo', '', 'bar']
    assert list_cast("foo, 'bar, baz', qux # doo ") == ['foo', "'bar, baz'", 'qux # doo']
    assert list_cast('foo, \'"bar", baz  \', qux # doo ') == ['foo', '\'"bar", baz  \'', 'qux # doo']


def test_basic_tuple_cast():
    tuple_cast = Tuple()

    assert tuple_cast('foo,bar') == ('foo', 'bar')
    assert tuple_cast('foo, bar') == ('foo', 'bar')
    assert tuple_cast(' foo , bar ') == ('foo', 'bar')
    assert tuple_cast(' foo ,, bar ') == ('foo', '', 'bar')
    assert tuple_cast("foo, 'bar, baz', qux # doo ") == ('foo', "'bar, baz'", 'qux # doo')
    assert tuple_cast('foo, \'"bar", baz  \', qux # doo ') == ('foo', '\'"bar", baz  \'', 'qux # doo')


def test_options():
    choices = {
        'option1': 'asd',
        'option2': 'def',
    }
    option = Option(choices)

    assert option('option1') == 'asd'
    assert option('option2') == 'def'


def test_fail_invalid_option_config():
    choices = {
        'option1': 'asd',
        'option2': 'def',
    }
    option = Option(choices)

    with pytest.raises(InvalidConfigurationError):
        option('unknown')


def test_if_cast_is_unbounded():
    assert config.eval('None') is None


@pytest.mark.parametrize('value', ['super-secret', 'super-secret(', '1 +', None])
def test_fail_invalid_eval_without_leaking_the_value(value):
    with pytest.raises(InvalidConfigurationError) as error:
        config.eval(value)

    assert 'super-secret' not in str(error.value)


@pytest.mark.parametrize(
    ('value', 'result'),
    [
        ('"string"', 'string'),
        ('["obj1", "obj2"]', ['obj1', 'obj2']),
        ('{"key": "value"}', {'key': 'value'}),
        ('null', None),
        (['already decoded object in default argument'], ['already decoded object in default argument']),
    ],
)
def test_basic_json_cast_values(value, result):
    json = JSON()
    assert json(value) == result


def test_fail_invalid_json_config():
    json = JSON()
    with pytest.raises(InvalidConfigurationError):
        json('invalid')


@pytest.mark.parametrize(
    ('kind', 'value', 'result'),
    [
        (dict, '{"key": "value"}', {'key': 'value'}),
        (list, '["obj1", "obj2"]', ['obj1', 'obj2']),
        (dict, {'key': 'value'}, {'key': 'value'}),
        (list, ['obj1', 'obj2'], ['obj1', 'obj2']),
    ],
)
def test_json_cast_checks_what_the_document_holds(kind, value, result):
    assert JSON()[kind](value) == result
    assert config.json[kind](value) == result


@pytest.mark.parametrize(
    ('kind', 'value'),
    [
        (dict, '["super-secret"]'),
        (dict, '"super-secret"'),
        (dict, 'null'),
        (list, '{"key": "super-secret"}'),
        (list, '42'),
        (dict, 'super-secret'),
    ],
)
def test_fail_json_document_of_another_kind_without_leaking_it(kind, value):
    with pytest.raises(InvalidConfigurationError) as error:
        config.json[kind](value)

    assert 'super-secret' not in str(error.value)


def test_json_cast_error_names_the_expected_kind():
    with pytest.raises(InvalidConfigurationError, match='JSON document is not a dict'):
        config.json[dict]('[]')


@pytest.mark.parametrize('kind', [str, int, dict[str, int], list[int], JSON(), 'dict'])
def test_fail_json_kind_that_is_not_dict_or_list(kind):
    with pytest.raises(TypeError, match='dict or list'):
        config.json[kind]


def test_json_cast_shortcut_is_not_changed_by_a_kind():
    assert config.json[dict]('{}') == {}
    assert config.json('[]') == []


def test_json_kind_cast_repr():
    assert repr(config.json[dict]) == 'JSONOf(kind=dict)'


def test_base64_cast_hands_its_content_to_a_json_cast_with_a_kind():
    encoded = base64.b64encode(b'{"type": "service_account"}').decode()

    assert config.base64[config.json[dict]](encoded) == {'type': 'service_account'}

    with pytest.raises(InvalidConfigurationError):
        config.base64[config.json[list]](encoded)


def test_base64_cast_returns_bytes():
    encoded = base64.b64encode(PRIVATE_KEY.encode()).decode()

    assert Base64()(encoded) == PRIVATE_KEY.encode()


def test_base64_cast_decodes_with_an_encoding():
    encoded = base64.b64encode(PRIVATE_KEY.encode()).decode()

    assert Base64('utf-8')(encoded) == PRIVATE_KEY


def test_base64_cast_accepts_binary_content():
    content = bytes(range(256))
    encoded = base64.b64encode(content).decode()

    assert Base64()(encoded) == content


def test_base64_cast_joins_wrapped_lines():
    content = PRIVATE_KEY.encode()
    wrapped = '\n'.join(textwrap.wrap(base64.b64encode(content).decode(), 76))

    assert '\n' in wrapped
    assert Base64()(wrapped) == content


def test_base64_cast_accepts_bytes_input():
    encoded = base64.b64encode(PRIVATE_KEY.encode())

    assert Base64()(encoded) == PRIVATE_KEY.encode()


def test_base64_cast_repr():
    assert repr(Base64('utf-8')) == "Base64(encoding='utf-8')"


def test_base64_cast_hands_its_content_to_another_cast():
    encoded = base64.b64encode(b'{"type": "service_account"}').decode()

    assert Base64()[JSON()](encoded) == {'type': 'service_account'}
    assert config.base64[config.json](encoded) == {'type': 'service_account'}


@pytest.mark.parametrize(
    ('cast', 'content', 'result'),
    [
        (Integer(), b'42', 42),
        (Boolean(), b'yes', True),
        (List(), b'a, b', ['a', 'b']),
        (List()[Integer()], b'1, 2', [1, 2]),
    ],
)
def test_base64_cast_content_reaches_the_other_cast_as_text(cast, content, result):
    encoded = base64.b64encode(content).decode()

    assert Base64()[cast](encoded) == result


def test_base64_cast_content_is_decoded_with_the_encoding_of_the_cast():
    latin1_content = bytes([99, 97, 102, 233])
    encoded = base64.b64encode(latin1_content).decode()

    assert Base64('latin-1')[List()](encoded) == [latin1_content.decode('latin-1')]

    with pytest.raises(InvalidConfigurationError):
        Base64()[List()](encoded)


def test_base64_cast_shortcut_is_not_changed_by_a_content_cast():
    encoded = base64.b64encode(b'42').decode()

    assert config.base64[config.int](encoded) == 42
    assert config.base64(encoded) == b'42'


def test_fail_invalid_content_in_a_base64_cast_without_leaking_it():
    encoded = base64.b64encode(b'super-secret').decode()

    with pytest.raises(InvalidConfigurationError) as error:
        Base64()[JSON()](encoded)

    assert 'super-secret' not in str(error.value)
    assert encoded not in str(error.value)


def test_fail_base64_content_cast_that_is_not_a_cast():
    with pytest.raises(TypeError, match='AbstractCast'):
        Base64()[int]


def test_base64_content_cast_repr():
    assert repr(Base64()[Base64()]) == "Base64Of(cast=Base64(encoding=None), encoding='utf-8')"


@pytest.mark.parametrize('value', ['not base64!', 42, None])
def test_fail_invalid_base64(value):
    with pytest.raises(InvalidConfigurationError):
        Base64()(value)


@pytest.mark.parametrize('value', ['YWJj=', 'YWJj==', 'YWJj===', 'YWJ', 'YW=j', '====', 'YWJjZB==', 'YWJj\u00ff'])
def test_fail_base64_that_is_not_canonically_encoded(value):
    with pytest.raises(InvalidConfigurationError):
        Base64()(value)


def test_base64_accepts_what_it_produces():
    for content in [b'', b'a', b'ab', b'abc', b'abcd', bytes(range(256))]:
        encoded = base64.b64encode(content).decode()
        assert Base64()(encoded) == content


def test_fail_base64_that_is_not_text():
    encoded = base64.b64encode(b'\xff\xfe binary').decode()

    with pytest.raises(InvalidConfigurationError):
        Base64('utf-8')(encoded)


def test_base64_error_never_leaks_the_secret():
    secret = base64.b64encode(PRIVATE_KEY.encode()).decode() + '!!!'

    with pytest.raises(InvalidConfigurationError) as error:
        Base64()(secret)

    assert 'PRIVATE KEY' not in str(error.value)
    assert secret not in str(error.value)


@pytest.mark.parametrize(
    ('cast', 'value'),
    [
        (Boolean(), 'super-secret'),
        (Option({'production': 1}), 'super-secret'),
        (JSON(), 'super-secret'),
        (Base64(), 'super-secret'),
        (Base64('utf-8'), base64.b64encode(b'\xff\xfe').decode()),
    ],
)
def test_no_cast_puts_the_rejected_value_in_its_error_message(cast, value):
    with pytest.raises(InvalidConfigurationError) as error:
        cast(value)

    assert 'super-secret' not in str(error.value)
    assert value not in str(error.value)


def test_option_cast_error_lists_the_valid_choices():
    option = Option({'production': 1, 'local': 2})

    with pytest.raises(InvalidConfigurationError) as error:
        option('unknown')

    assert "'production'" in str(error.value)
    assert "'local'" in str(error.value)


def test_base64_cast_shortcut(monkeypatch):
    monkeypatch.setenv('CREDENTIALS', base64.b64encode(b'{"type": "service_account"}').decode())

    assert config('CREDENTIALS', cast=config.base64) == b'{"type": "service_account"}'


@pytest.mark.parametrize(
    ('cast', 'value', 'result'),
    [
        (Integer(), '42', 42),
        (Integer(), 42, 42),
        (Float(), '1.5', 1.5),
        (Float(), '2', 2.0),
    ],
)
def test_number_casts(cast, value, result):
    assert cast(value) == result


@pytest.mark.parametrize(
    ('cast', 'value'),
    [
        (Integer(), 'super-secret'),
        (Integer(), '1.5'),
        (Integer(), None),
        (Float(), 'super-secret'),
        (Float(), None),
    ],
)
def test_fail_invalid_number_without_leaking_the_value(cast, value):
    with pytest.raises(InvalidConfigurationError) as error:
        cast(value)

    assert 'super-secret' not in str(error.value)


def test_sequence_casts_convert_their_elements_with_another_cast():
    assert List()[Integer()]('1, 2, 3') == [1, 2, 3]
    assert Tuple()[Float()]('1.5, 2') == (1.5, 2.0)
    assert config.list[config.boolean]('yes, no') == [True, False]


def test_sequence_cast_keeps_its_options_when_given_an_element_cast():
    assert List(delimiter=';')[Integer()]('1; 2') == [1, 2]


def test_sequence_cast_shortcut_is_not_changed_by_an_element_cast():
    assert config.list[config.int]('1, 2') == [1, 2]
    assert config.list('1, 2') == ['1', '2']


def test_fail_invalid_element_in_a_sequence_cast():
    with pytest.raises(InvalidConfigurationError):
        List()[Integer()]('1, two')


@pytest.mark.parametrize(
    ('cast', 'value', 'result'),
    [
        (List(), ['a', 'b'], ['a', 'b']),
        (List(), ('a', 'b'), ['a', 'b']),
        (List(), [80, 443], ['80', '443']),
        (List(), [], []),
        (List()[Integer()], [80, '443'], [80, 443]),
        (Tuple(), ['a', 'b'], ('a', 'b')),
        (Tuple()[Integer()], (80, 443), (80, 443)),
        (List(), [' padded ', 'a,b'], [' padded ', 'a,b']),
    ],
)
def test_sequence_cast_takes_a_value_that_already_is_a_sequence(cast, value, result):
    assert cast(value) == result


def test_sequence_cast_checks_the_elements_of_a_sequence():
    with pytest.raises(InvalidConfigurationError, match='not a valid integer'):
        List()[Integer()]([80, 'https'])


def test_default_that_is_a_list_goes_through_the_list_cast_unchanged():
    assert config('MISSING_HOSTS', default=['a', 'b'], cast=config.list) == ['a', 'b']
    assert config('MISSING_PORTS', default=[80, 443], cast=config.list[config.int]) == [80, 443]


@pytest.mark.parametrize('cast', [List(), Tuple(), List()[Integer()]])
@pytest.mark.parametrize('value', [None, 42, 1.5, b'a,b', {'a': 1}, {'a', 'b'}])
def test_fail_sequence_cast_given_what_is_not_text_or_a_sequence(cast, value):
    with pytest.raises(InvalidConfigurationError, match='not a valid sequence'):
        cast(value)


def test_fail_default_that_is_none_through_the_list_cast_names_the_setting():
    with pytest.raises(InvalidConfigurationError, match="Configuration 'MISSING_HOSTS' is invalid"):
        config('MISSING_HOSTS', default=None, cast=config.list)


def test_fail_sequence_element_cast_that_is_not_a_cast():
    with pytest.raises(TypeError, match='AbstractCast'):
        List()[int]

    with pytest.raises(TypeError, match='AbstractCast'):
        Tuple()[int]


def test_every_cast_shortcut_is_a_cast():
    shortcuts = ['boolean', 'int', 'float', 'list', 'tuple', 'eval', 'json', 'base64']

    for shortcut in shortcuts:
        assert isinstance(getattr(config, shortcut), AbstractCast)

    assert isinstance(config.option({'production': 1}), AbstractCast)
