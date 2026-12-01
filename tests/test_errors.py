import pytest

from stackchecks.errors import(
  DEFAULT_TIMEOUT, ConfigError, fail, get_int, get_number, get_str, get_percent, required_keys
) 
CTX= "stackcheck.yaml, check #1"

def test_fail_raises_config_error():
    with pytest.raises(ConfigError, match="boom"):
        fail("boom")

def test_default_timeout_const():
    assert DEFAULT_TIMEOUT== 10.0

class TestRequiredKeys:
    def test_ok(self):
        required_keys(
            # what we want to check
            {"type": "x", "a": 1},
            required=("a",),
            allowed=frozenset({"a", "type"}),
            ctx=CTX,
        )
    def test_missing(self):
        with pytest.raises(ConfigError, match="missing required key"):
            required_keys(
                {"a": 1},
                required= {"a": "b"},
                allowed= frozenset({"a", "b", "type"}),
                ctx=CTX,
            )

    #important when user makes mistakes when writting a type ex: expected->excpecteed 
    def test_unknown_keys_types(self):
        with pytest.raises(ConfigError, match="unknown type"):
            required_keys(
                {"a": "x", "excepteed_status": 1},
                required=("a",),
                allowed= frozenset({"a", "type"}),
                ctx=CTX,  
            )        

class TestGetStr:
    def test_valid_and_missing(self):
        assert get_str({"http": "example.com"},"http",CTX)== "example"
        assert get_str({}, "http", CTX) is None

      #decorator to make a bunch of tests 
        @pytest.mark.parametrize("value", ["", "  ",4, ["example.com"], None])
        def rejects_non_strings_or_empty(self, value):
            with pytest.raises(ConfigError, match= " 'http' must be a non-empty string"):
                get_str({"http": value}, "http", CTX)

class TestGetInt:
    def test_valid_and_missing(self):
        assert get_int({"port": 5432}, "port", CTX, lo=1, hi= 65535)== 5432
        assert get_int({}, "port", CTX, lo=1, hi= 65535)is None
    def test_if_out_of_range(self):
        with pytest.raises(ConfigError, match= "out of range must be in [1, 65535]"):
            get_int({"port": 75000}, "port", CTX, lo=1,hi=65535)
    def test_if_less_than1(self):
        with pytest.raises(ConfigError, match="out of range must be in [1, 65535]"):
            get_int({"port": "0"}, "port", CTX, lo=1, hi=65535)

    @pytest.mark.parametrize("value", [False, "1",
    5.3, None ])
    def test_rejects_others(self, value):
        with pytest.raises(ConfigError, match="must be an integer"):
            get_int({"port": value}, "port",CTX,li=1, hi= 65535)


class TestGetNumber:
    def test_valid_and_missing(self):
        assert get_number({"timeout": 5}, "timeout", CTX) == 5.0
        assert get_number({}, "timeout", CTX) is None

    @pytest.mark.parametrize("value", [True, "5", None])
    def test_rejects_non_numbers(self, value):
        with pytest.raises(ConfigError, match=" 'timeout' must be a number"):
            get_number({"timeout": value}, "timeout", CTX)

    def test_positive_flag(self):
        with pytest.raises(ConfigError, match="greater than 0"):
            get_number({"timeout": 0}, "timeout", CTX, positive=True)


class TestGetPercent:
    def test_boundaries(self):
        assert get_percent({"threshold": 100}, "threshold", CTX) == 100.0
        assert get_percent({"threshold": 1}, "threshold", CTX) == 1.0

    @pytest.mark.parametrize("value", [0, 101, -5, "90", True])
    def test_rejects_out_of_range(self, value):
        with pytest.raises(ConfigError, match=r"range \(0, 100\]"):
            get_percent({"threshold": value}, "threshold", CTX)
