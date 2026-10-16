# Tests for the planner output parser. Every case here is a real shape
# that LLMs produce in the wild.

from agentcore.parser import parse_planner_output      # The parser.
from agentcore.errors import ParseError               # Expected failure.
import pytest                                          # Test framework.


def test_plain_json():
    # The happy path: planner returns clean JSON.
    out = parse_planner_output(
        '{"thought":"x","tool":null,"args":{},"final":false}'
    )
    assert out["thought"] == "x"
    assert out["tool"] is None
    assert out["final"] is False


def test_fenced_json():
    # LLM wraps JSON in markdown fences. Parser must strip them.
    raw = (
        "```json\n"
        '{"thought":"y","tool":"http_request","args":{"method":"GET","url":"http://x"},"final":false}'
        "\n```"
    )
    out = parse_planner_output(raw)
    assert out["tool"] == "http_request"
    assert out["args"]["url"] == "http://x"


def test_trailing_comma():
    # LLM leaves a trailing comma. The repair pass removes it.
    out = parse_planner_output('{"thought":"z","tool":null,}')
    assert out["thought"] == "z"


def test_single_quotes():
    # LLM uses single quotes instead of double. Repair pass converts.
    out = parse_planner_output("{'thought':'q','tool':null,'args':{},'final':false}")
    assert out["thought"] == "q"


def test_missing_fields_default():
    # Minimal object. Parser fills in safe defaults for missing keys.
    out = parse_planner_output('{"thought":"only this"}')
    assert out["thought"] == "only this"
    assert out["tool"] is None
    assert out["args"] == {}
    assert out["final"] is False


def test_args_not_dict():
    # Planner sent args as a list. Parser must replace with empty dict.
    out = parse_planner_output('{"thought":"x","tool":"t","args":[1,2,3],"final":false}')
    assert out["args"] == {}


def test_bad_input():
    # Total garbage. Must raise ParseError, not crash with JSONDecodeError.
    with pytest.raises(ParseError):
        parse_planner_output("not json at all")


def test_empty_input():
    # None input. Also a ParseError.
    with pytest.raises(ParseError):
        parse_planner_output(None)
