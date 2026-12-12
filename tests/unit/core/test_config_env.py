"""Tests for ``${NAME}`` environment placeholder expansion."""

import pytest

from core.config_env import (
    expand_env_placeholders,
    find_env_placeholders,
    find_missing_env_vars,
)
from core.validators import ConfigurationError


class TestExpandEnvPlaceholders:
    def test_replaces_placeholder_when_variable_is_set(self):
        config = {"plugins": {"socrata": {"app_token": "${SOCRATA_APP_TOKEN}"}}}

        result = expand_env_placeholders(config, {"SOCRATA_APP_TOKEN": "abc123"})

        assert result["plugins"]["socrata"]["app_token"] == "abc123"

    def test_raises_naming_variable_and_key_when_variable_is_missing(self):
        config = {"plugins": {"socrata": {"app_token": "${SOCRATA_APP_TOKEN}"}}}

        with pytest.raises(ConfigurationError) as excinfo:
            expand_env_placeholders(config, {})

        message = str(excinfo.value)
        assert "SOCRATA_APP_TOKEN" in message
        assert "plugins.socrata.app_token" in message

    def test_reports_every_missing_variable(self):
        config = {
            "plugins": {
                "ckan": {"api_key": "${CKAN_API_KEY}"},
                "arcgis": {"token": "${ARCGIS_TOKEN}"},
            }
        }

        with pytest.raises(ConfigurationError) as excinfo:
            expand_env_placeholders(config, {})

        message = str(excinfo.value)
        assert "CKAN_API_KEY" in message
        assert "ARCGIS_TOKEN" in message

    def test_expands_nested_keys_and_list_items(self):
        config = {
            "a": {"b": {"c": "${DEEP}"}},
            "items": ["plain", {"key": "${IN_LIST}"}, "${DEEP}"],
        }

        result = expand_env_placeholders(config, {"DEEP": "d", "IN_LIST": "l"})

        assert result == {
            "a": {"b": {"c": "d"}},
            "items": ["plain", {"key": "l"}, "d"],
        }

    @pytest.mark.parametrize(
        "value",
        ["https://data.example.gov", "", 120, 1.5, True, None],
    )
    def test_leaves_values_without_placeholder_unchanged(self, value):
        config = {"plugins": {"ckan": {"field": value}}}

        result = expand_env_placeholders(config, {})

        assert result == config

    @pytest.mark.parametrize("value", ["$NAME", "price: $5", "${}", "${1BAD}", "$ {X}"])
    def test_leaves_text_that_is_not_a_braced_placeholder_alone(self, value):
        config = {"field": value}

        assert expand_env_placeholders(config, {"NAME": "x", "X": "y"}) == config

    def test_expands_placeholder_inside_longer_text(self):
        config = {"header": "Bearer ${TOKEN} / ${TOKEN}"}

        result = expand_env_placeholders(config, {"TOKEN": "t0k"})

        assert result["header"] == "Bearer t0k / t0k"

    def test_empty_variable_counts_as_set(self):
        config = {"app_token": "${SOCRATA_APP_TOKEN}"}

        result = expand_env_placeholders(config, {"SOCRATA_APP_TOKEN": ""})

        assert result["app_token"] == ""

    def test_does_not_modify_the_input(self):
        config = {"plugins": {"socrata": {"app_token": "${T}"}}, "items": ["${T}"]}

        expand_env_placeholders(config, {"T": "secret"})

        assert config == {
            "plugins": {"socrata": {"app_token": "${T}"}},
            "items": ["${T}"],
        }

    def test_does_not_expand_keys(self):
        config = {"${KEY}": "value"}

        assert expand_env_placeholders(config, {"KEY": "x"}) == config

    def test_reads_process_environment_by_default(self, monkeypatch):
        monkeypatch.setenv("OPENCONTEXT_TEST_TOKEN", "from-env")

        result = expand_env_placeholders({"token": "${OPENCONTEXT_TEST_TOKEN}"})

        assert result["token"] == "from-env"

    def test_handles_empty_config(self):
        assert expand_env_placeholders(None, {}) is None


class TestFindEnvPlaceholders:
    def test_lists_key_paths_and_names_in_order(self):
        config = {
            "plugins": {"socrata": {"app_token": "${SOCRATA_APP_TOKEN}"}},
            "items": ["x", "${SECOND}"],
        }

        assert find_env_placeholders(config) == [
            ("plugins.socrata.app_token", "SOCRATA_APP_TOKEN"),
            ("items[1]", "SECOND"),
        ]

    def test_returns_empty_list_without_placeholders(self):
        assert find_env_placeholders({"plugins": {"ckan": {"enabled": True}}}) == []


class TestFindMissingEnvVars:
    def test_returns_only_unset_variables(self):
        config = {"a": "${SET}", "b": "${UNSET}"}

        assert find_missing_env_vars(config, {"SET": "1"}) == [("b", "UNSET")]

    def test_reads_process_environment_by_default(self, monkeypatch):
        monkeypatch.delenv("OPENCONTEXT_TEST_UNSET", raising=False)

        assert find_missing_env_vars({"k": "${OPENCONTEXT_TEST_UNSET}"}) == [
            ("k", "OPENCONTEXT_TEST_UNSET")
        ]
