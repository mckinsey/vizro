import functools
from datetime import date, datetime, time
from typing import Literal

import dash_bootstrap_components as dbc
import pandas as pd
import pytest
from asserts import assert_component_equal
from dash import dcc, html

import vizro.models as vm
import vizro.plotly.express as px
from vizro import Vizro
from vizro.actions import set_controls
from vizro.actions._update_targets import update_targets
from vizro.managers import data_manager, model_manager
from vizro.models._controls.filter import (
    Filter,
    _coerce_temporal,
    _dataframe_path_to_cascader_options,
    _ensure_path_in_tree,
    _filter_between,
    _filter_hierarchical_isin,
    _filter_isin,
)


@pytest.fixture
def managers_column_different_type():
    """Instantiates the managers with a page and two graphs sharing the same column but of different data types."""
    df_numerical = pd.DataFrame({"shared_column": [1]})
    df_date = pd.DataFrame({"shared_column": [datetime(2024, 1, 1)]})
    df_datetime = pd.DataFrame({"shared_column": [datetime(2024, 1, 1, 10, 0)]})
    df_time = pd.DataFrame({"shared_column": [time(10, 0)]})
    df_categorical = pd.DataFrame({"shared_column": ["a"]})
    df_boolean = pd.DataFrame({"shared_column": [False]})

    vm.Page(
        id="test_page",
        title="Page Title",
        components=[
            vm.Graph(id="column_numerical", figure=px.scatter(df_numerical)),
            vm.Graph(id="column_date", figure=px.scatter(df_date)),
            vm.Graph(id="column_datetime", figure=px.scatter(df_datetime)),
            vm.Graph(id="column_time", figure=px.scatter(df_time)),
            vm.Graph(id="column_categorical", figure=px.scatter(df_categorical)),
            vm.Graph(id="column_boolean", figure=px.scatter(df_boolean)),
        ],
    )
    Vizro._pre_build()


@pytest.fixture
def managers_column_only_exists_in_some():
    """Dataframes with column_numerical and column_categorical, which can be different lengths."""
    vm.Page(
        id="test_page",
        title="Page Title",
        components=[
            vm.Graph(id="column_numerical_exists_1", figure=px.scatter(pd.DataFrame({"column_numerical": [1]}))),
            vm.Graph(id="column_numerical_exists_2", figure=px.scatter(pd.DataFrame({"column_numerical": [1, 2]}))),
            vm.Graph(id="column_numerical_exists_empty", figure=px.scatter(pd.DataFrame({"column_numerical": []}))),
            vm.Graph(id="column_categorical_exists_1", figure=px.scatter(pd.DataFrame({"column_categorical": ["a"]}))),
            vm.Graph(
                id="column_categorical_exists_2", figure=px.scatter(pd.DataFrame({"column_categorical": ["a", "b"]}))
            ),
            vm.Graph(
                id="column_date_exists_1",
                figure=px.scatter(pd.DataFrame({"column_date": [datetime(2024, 1, 1)]})),
            ),
            vm.Graph(
                id="column_date_exists_2",
                figure=px.scatter(pd.DataFrame({"column_date": [datetime(2024, 1, 1), datetime(2024, 1, 2)]})),
            ),
            vm.Graph(
                id="column_datetime_exists_1",
                figure=px.scatter(pd.DataFrame({"column_datetime": [datetime(2024, 1, 1, 10, 0)]})),
            ),
            vm.Graph(
                id="column_datetime_exists_2",
                figure=px.scatter(
                    pd.DataFrame({"column_datetime": [datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 11, 0)]})
                ),
            ),
            vm.Graph(
                id="column_time_exists_1",
                figure=px.scatter(pd.DataFrame({"column_time": [time(10, 0)]})),
            ),
            vm.Graph(
                id="column_time_exists_2",
                figure=px.scatter(pd.DataFrame({"column_time": [time(10, 0), time(11, 0)]})),
            ),
            vm.Graph(id="column_boolean_exists_1", figure=px.scatter(pd.DataFrame({"column_boolean": [True, False]}))),
            vm.Graph(id="column_boolean_exists_2", figure=px.scatter(pd.DataFrame({"column_boolean": [True, False]}))),
            vm.Graph(
                id="column_hierarchical_exists_1",
                figure=px.scatter(
                    pd.DataFrame(
                        {
                            "column_hierarchical_parent": ["Eu", "Eu"],
                            "column_hierarchical_leaf": ["DE", "FR"],
                        }
                    )
                ),
            ),
            vm.Graph(
                id="column_hierarchical_exists_2",
                figure=px.scatter(
                    pd.DataFrame(
                        {
                            "column_hierarchical_parent": ["Eu", "As"],
                            "column_hierarchical_leaf": ["FR", "JP"],
                        }
                    )
                ),
            ),
        ],
    )
    Vizro._pre_build()


@pytest.fixture
def target_to_data_frame():
    return {
        "column_numerical_exists_1": pd.DataFrame(
            {
                "column_numerical": [1, 2],
            }
        ),
        "column_numerical_exists_2": pd.DataFrame(
            {
                "column_numerical": [2, 3],
            }
        ),
        "column_categorical_exists_1": pd.DataFrame(
            {
                "column_categorical": ["a", "b"],
            }
        ),
        "column_categorical_exists_2": pd.DataFrame(
            {
                "column_categorical": ["b", "c"],
            }
        ),
        "column_date_exists_1": pd.DataFrame(
            {
                "column_date": [datetime(2024, 1, 1), datetime(2024, 1, 2)],
            }
        ),
        "column_date_exists_2": pd.DataFrame(
            {
                "column_date": [datetime(2024, 1, 2), datetime(2024, 1, 3)],
            }
        ),
        "column_datetime_exists_1": pd.DataFrame(
            {
                "column_datetime": [datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 11, 0)],
            }
        ),
        "column_datetime_exists_2": pd.DataFrame(
            {
                "column_datetime": [datetime(2024, 1, 2, 10, 0), datetime(2024, 1, 3, 11, 0)],
            }
        ),
        "column_time_exists_1": pd.DataFrame(
            {
                "column_time": [time(10, 0), time(11, 0)],
            }
        ),
        "column_time_exists_2": pd.DataFrame(
            {
                "column_time": [time(11, 0), time(12, 0)],
            }
        ),
        "column_boolean_exists_1": pd.DataFrame(
            {
                "column_boolean": [True, False],
            }
        ),
        "column_boolean_exists_2": pd.DataFrame(
            {
                "column_boolean": [False, True],
            }
        ),
        "column_hierarchical_exists_1": pd.DataFrame(
            {
                "column_hierarchical_parent": ["Eu", "Eu"],
                "column_hierarchical_leaf": ["DE", "FR"],
            }
        ),
        "column_hierarchical_exists_2": pd.DataFrame(
            {
                "column_hierarchical_parent": ["Eu", "As"],
                "column_hierarchical_leaf": ["FR", "JP"],
            }
        ),
    }


@pytest.fixture
def managers_datetime_dynamic_data():
    """Page with a graph backed by a dynamic datetime data source (a datetime column with a time-of-day).

    The time-of-day component makes the column type "datetime" (not "date"), so a DateTimePicker is allowed
    and, because the data source is dynamic, the filter becomes dynamic through the picker's date portion.
    """

    def _load(first_n=None):
        df = pd.DataFrame(
            {
                "column_datetime": [
                    datetime(2024, 1, 1, 8, 0),
                    datetime(2024, 1, 2, 10, 0),
                    datetime(2024, 1, 3, 20, 0),
                ],
                "y": [1, 2, 3],
            }
        )
        return df.head(first_n) if first_n else df

    data_manager["dynamic_datetime"] = _load
    vm.Page(
        id="test_page",
        title="Page Title",
        components=[vm.Graph(id="dt_graph", figure=px.scatter("dynamic_datetime", x="column_datetime", y="y"))],
    )
    Vizro._pre_build()


@pytest.fixture
def managers_hierarchical_page():
    """Page with a single graph whose dataframe has hierarchical continent/country columns plus a datetime leaf."""
    df = pd.DataFrame(
        {
            "continent": ["Eu", "Eu", "As"],
            "country": ["DE", "FR", "JP"],
            "joined_at": pd.to_datetime(["2024-01-31", "2024-02-29", "2024-03-30"]),
            "gdp": [1.0, 2.0, 3.0],
        }
    )
    vm.Page(
        id="test_page",
        title="Page Title",
        components=[vm.Graph(id="hier_graph", figure=px.scatter(df, x="country", y="gdp"))],
    )
    Vizro._pre_build()


class TestFilterFunctions:
    @pytest.mark.parametrize(
        "data, value, expected",
        [
            ([1, 2, 3, 4, 5], [2.5, 3.5], [False, False, True, False, False]),  # Standard test
            ([1, 2, 3, 4, 5], [2, 4], [False, True, True, True, False]),  # Test for inclusive both ends
            ([1, 2, 3, 4, 5], [1, 5], [True, True, True, True, True]),  # Test for inclusive all
            ([1, 2, 3, 4, 5], [4, 2], [False, False, False, False, False]),  # Test for inverted values
            ([], [2, 4], pd.Series([], dtype=bool)),  # Test for empty series
            ([1.1, 2.2, 3.3, 4.4, 5.5], [2.1, 4.5], [False, True, True, True, False]),  # Test with float data
        ],
    )
    def test_filter_between(self, data, value, expected):
        series = pd.Series(data)
        expected = pd.Series(expected)
        result = _filter_between(series, value)
        pd.testing.assert_series_equal(result, expected)

    @pytest.mark.parametrize(
        "data, value, expected",
        [
            # Standard test
            (
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 2, 1),
                    datetime(2024, 3, 1),
                    datetime(2024, 4, 1),
                    datetime(2024, 5, 1),
                ],
                ["2024-02-01", "2024-03-01"],
                [False, True, True, False, False],
            ),
            # Test with dates for inclusive both ends
            (
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 2, 1),
                    datetime(2024, 3, 1),
                    datetime(2024, 4, 1),
                    datetime(2024, 5, 1),
                ],
                ["2024-01-01", "2024-05-01"],
                [True, True, True, True, True],
            ),
            # Test with no result
            (
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 2, 1),
                    datetime(2024, 3, 1),
                    datetime(2024, 4, 1),
                    datetime(2024, 5, 1),
                ],
                ["2024-06-01", "2024-07-01"],
                [False, False, False, False, False],
            ),
            # Test for inverted values
            (
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 2, 1),
                    datetime(2024, 3, 1),
                    datetime(2024, 4, 1),
                    datetime(2024, 5, 1),
                ],
                ["2024-03-01", "2024-02-01"],
                [False, False, False, False, False],
            ),
            # Test with no result
            ([], ["2024-02-01", "2024-03-01"], pd.Series([], dtype=bool)),  # Test for empty series
            # Test with time part in the date
            (
                [
                    datetime(2024, 1, 1, 20, 20, 20),
                    datetime(2024, 2, 1, 20, 20, 20),
                    datetime(2024, 3, 1, 20, 20, 20),
                    datetime(2024, 4, 1, 20, 20, 20),
                    datetime(2024, 5, 1, 20, 20, 20),
                ],
                ["2024-02-01", "2024-03-01"],
                [False, True, True, False, False],
            ),
        ],
    )
    def test_filter_between_date(self, data, value, expected):
        series = pd.Series(data)
        expected = pd.Series(expected)
        result = _filter_between(series, value)
        pd.testing.assert_series_equal(result, expected)

    @pytest.mark.parametrize(
        "data, value, expected",
        [
            # Standard test
            (
                [time(8, 0), time(10, 0), time(12, 0)],
                ["09:00", "11:00"],
                [False, True, False],
            ),
            # Test for inclusive both ends
            (
                [time(9, 0), time(11, 0), time(17, 0)],
                ["09:00", "17:00"],
                [True, True, True],
            ),
            # Midnight-crossing range: >= 21:00 OR <= 03:00
            (
                [time(22, 0), time(2, 0), time(12, 0), time(21, 0), time(6, 0)],
                ["21:00", "03:00"],
                [True, True, False, True, False],
            ),
            # Midnight-crossing range edge case
            (
                [time(0, 0), time(12, 0), time(23, 59)],
                ["23:00", "01:00"],
                [True, False, True],
            ),
            # Datetime series filtered by time range
            (
                [
                    datetime(2024, 1, 1, 8, 0),
                    datetime(2024, 1, 2, 10, 0),
                    datetime(2024, 1, 3, 20, 0),
                ],
                ["09:00", "12:00"],
                [False, True, False],
            ),
            # Equal bounds (single value)
            (
                [time(9, 0), time(10, 0)],
                ["10:00", "10:00"],
                [False, True],
            ),
            # Time-of-day column stored as "HH:MM" strings rather than datetime64
            (
                ["08:00", "10:00", "12:00"],
                ["09:00", "11:00"],
                [False, True, False],
            ),
            # Time-of-day column stored as "HH:MM:SS" strings
            (
                ["08:00:00", "10:00:30", "12:00:00"],
                ["09:00", "11:00"],
                [False, True, False],
            ),
            # Midnight-crossing range on a string column
            (
                ["22:00", "02:00", "12:00"],
                ["21:00", "03:00"],
                [True, True, False],
            ),
            # Nulls in a string column do not match and do not raise
            (
                ["08:00", None, "10:00"],
                ["09:00", "11:00"],
                [False, False, True],
            ),
            # Nulls in a time column do not match and do not raise
            (
                [time(8, 0), None, time(10, 0)],
                ["09:00", "11:00"],
                [False, False, True],
            ),
        ],
    )
    def test_filter_between_time(self, data, value, expected):
        series = pd.Series(data)
        expected = pd.Series(expected)
        result = _filter_between(series, value)
        pd.testing.assert_series_equal(result, expected)

    @pytest.mark.parametrize(
        "data, value, expected",
        [
            ([1, 2, 3, 4, 5], [2, 4], [False, True, False, True, False]),  # Test for integers
            (["apple", "banana", "orange"], ["banana", "grape"], [False, True, False]),  # Test for strings
            ([1.1, 2.2, 3.3, 4.4, 5.5], [2.2, 4.4], [False, True, False, True, False]),  # Test for float values
            ([1, 2, 3, 4, 5], [], [False, False, False, False, False]),  # Test for empty value list
            ([True, False, True, False], [True], [True, False, True, False]),  # Test for boolean True/False values
            ([True, False, True, False], [False], [False, True, False, True]),  # Test for boolean True/False values
            ([True, False, True, False], [True, False], [True, True, True, True]),  # Test for boolean both values
            ([True, False, True, False], [], [False, False, False, False]),  # Test for boolean empty value list
            ([1, 0, 1, 0], [1], [True, False, True, False]),  # Test for boolean 0/1 values
            ([1, 0, 1, 0], [0], [False, True, False, True]),  # Test for boolean 0/1 values
            ([1, 0, 1, 0], [1, 0], [True, True, True, True]),  # Test for boolean 0/1 both values
            ([1, 0, 1, 0], [], [False, False, False, False]),  # Test for boolean 0/1 empty value list
            # Test pandas automatic boolean/numeric conversion (crucial for Switch with 0/1 columns)
            ([0, 1, 0, 1], [False], [True, False, True, False]),  # 0/1 data filtered with False
            ([0, 1, 0, 1], [True], [False, True, False, True]),  # 0/1 data filtered with True
            ([False, True, False, True], [0], [True, False, True, False]),  # True/False data filtered with 0
            ([False, True, False, True], [1], [False, True, False, True]),  # True/False data filtered with 1
        ],
    )
    def test_filter_isin(self, data, value, expected):
        series = pd.Series(data)
        expected = pd.Series(expected)
        result = _filter_isin(series, value)
        pd.testing.assert_series_equal(result, expected)

    @pytest.mark.parametrize(
        "data, value, expected",
        [
            # Standard test
            (
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 2, 1),
                    datetime(2024, 3, 1),
                    datetime(2024, 4, 1),
                    datetime(2024, 5, 1),
                ],
                ["2024-02-01"],
                [False, True, False, False, False],
            ),
            # Multiple values
            (
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 2, 1),
                    datetime(2024, 3, 1),
                    datetime(2024, 2, 1),
                    datetime(2024, 2, 1),
                ],
                ["2024-02-01"],
                [False, True, False, True, True],
            ),
            # Test with no result
            (
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 2, 1),
                    datetime(2024, 3, 1),
                    datetime(2024, 4, 1),
                    datetime(2024, 5, 1),
                ],
                ["2024-06-01"],
                [False, False, False, False, False],
            ),
            # Test for empty value list
            (
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 2, 1),
                    datetime(2024, 3, 1),
                    datetime(2024, 4, 1),
                    datetime(2024, 5, 1),
                ],
                [],
                [False, False, False, False, False],
            ),
            # Test with time part in the date
            (
                [
                    datetime(2024, 1, 1, 20, 20, 20),
                    datetime(2024, 2, 1, 20, 20, 20),
                    datetime(2024, 3, 1, 20, 20, 20),
                    datetime(2024, 4, 1, 20, 20, 20),
                    datetime(2024, 5, 1, 20, 20, 20),
                ],
                ["2024-02-01"],
                [False, True, False, False, False],
            ),
        ],
    )
    def test_filter_isin_date(self, data, value, expected):
        series = pd.Series(data)
        expected = pd.Series(expected)
        result = _filter_isin(series, value)
        pd.testing.assert_series_equal(result, expected)

    @pytest.mark.parametrize(
        "data, value, expected",
        [
            ([date(2024, 1, 1), date(2024, 1, 5)], ["2024-01-01"], [True, False]),
            ([date(2024, 1, 1), None, date(2024, 1, 5)], ["2024-01-01", "2024-01-05"], [True, False, True]),
        ],
    )
    def test_filter_isin_date_objects(self, data, value, expected):
        """A column of datetime.date objects is filtered by the date strings that Dash sends back."""
        result = _filter_isin(pd.Series(data), value)
        pd.testing.assert_series_equal(result, pd.Series(expected))

    @pytest.mark.parametrize(
        "data, value, expected",
        [
            (
                [date(2024, 1, 1), date(2024, 1, 5), date(2024, 1, 10)],
                ["2024-01-01", "2024-01-05"],
                [True, True, False],
            ),
            ([date(2024, 1, 1), None, date(2024, 1, 10)], ["2024-01-01", "2024-01-10"], [True, False, True]),
        ],
    )
    def test_filter_between_date_objects(self, data, value, expected):
        """A column of datetime.date objects is filtered by a range of date strings, both ends included."""
        result = _filter_between(pd.Series(data), value)
        pd.testing.assert_series_equal(result, pd.Series(expected))

    @pytest.mark.parametrize(
        "data, value, expected",
        [
            # Time series filtered by HH:MM:SS value
            (
                [time(9, 0, 0), time(10, 0, 0), time(11, 0, 0)],
                ["10:00:00"],
                [False, True, False],
            ),
            # Duplicate matches
            (
                [time(9, 0, 0), time(10, 0, 0), time(10, 0, 0), time(11, 0, 0)],
                ["10:00:00"],
                [False, True, True, False],
            ),
            # Microseconds are stripped (HH:MM:SS format keeps seconds, drops microseconds)
            (
                [time(10, 30, 0, 123456), time(10, 30, 0, 999), time(10, 30, 1, 0)],
                ["10:30:00"],
                [True, True, False],
            ),
            # HH:MM input strips both seconds and microseconds from series
            (
                [time(10, 30, 15), time(10, 30, 45), time(11, 0, 0)],
                ["10:30"],
                [True, True, False],
            ),
            # Datetime series filtered by time value
            (
                [
                    datetime(2024, 1, 1, 10, 0, 0),
                    datetime(2024, 1, 2, 11, 0, 0),
                    datetime(2024, 1, 3, 10, 0, 0),
                ],
                ["10:00:00"],
                [True, False, True],
            ),
            # Time-of-day column stored as "HH:MM" strings rather than datetime64
            (
                ["09:00", "10:00", "11:00"],
                ["10:00"],
                [False, True, False],
            ),
            # Time-of-day column stored as "HH:MM:SS" strings
            (
                ["09:00:00", "10:00:00", "11:00:00"],
                ["10:00:00"],
                [False, True, False],
            ),
            # HH:MM input strips seconds from a string column too
            (
                ["10:30:15", "10:30:45", "11:00:00"],
                ["10:30"],
                [True, True, False],
            ),
            # Seconds are kept when the input has them, so a differing second does not match
            (
                ["10:30:15", "10:30:45"],
                ["10:30:15"],
                [True, False],
            ),
            # Nulls in a time column do not match and do not raise
            (
                [time(9, 0), None, time(10, 0)],
                ["10:00"],
                [False, False, True],
            ),
            # Nulls in a string column do not match and do not raise
            (
                ["09:00", None, "10:00"],
                ["10:00"],
                [False, False, True],
            ),
            # Values that cannot be read as a time of day simply do not match
            (
                ["10:00", "not a time"],
                ["10:00"],
                [True, False],
            ),
            # A date carries no time of day, so it must not be read as midnight and match a midnight filter
            (
                ["2024-01-01", "00:00"],
                ["00:00"],
                [False, True],
            ),
            (
                [date(2024, 1, 1), time(0, 0)],
                ["00:00"],
                [False, True],
            ),
            # A datetime does carry a time of day, so its time part is used
            (
                [datetime(2024, 1, 1, 10, 30), time(9, 0)],
                ["10:30"],
                [True, False],
            ),
        ],
    )
    def test_filter_isin_time(self, data, value, expected):
        series = pd.Series(data)
        expected = pd.Series(expected)
        result = _filter_isin(series, value)
        pd.testing.assert_series_equal(result, expected)

    @pytest.mark.parametrize(
        "data, value, normalize_precision, expected_series, expected_value",
        [
            # Time value + datetime series: both coerced to datetime.time objects.
            (
                [datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 11, 30)],
                ["10:00", "11:30"],
                False,
                [time(10, 0), time(11, 30)],
                [time(10, 0), time(11, 30)],
            ),
            # Time value + time series + normalize_precision=True with HH:MM input:
            # strips microseconds AND seconds from the series.
            (
                [time(10, 30, 15, 123), time(11, 0, 45)],
                ["10:30"],
                True,
                [time(10, 30), time(11, 0)],
                [time(10, 30)],
            ),
            # Time value + time series + normalize_precision=True with HH:MM:SS input:
            # strips microseconds ONLY from the series.
            (
                [time(10, 30, 15, 123456), time(11, 0, 45, 999)],
                ["10:30:15"],
                True,
                [time(10, 30, 15), time(11, 0, 45)],
                [time(10, 30, 15)],
            ),
            # Time value + time series + normalize_precision=False: series passes through unchanged.
            (
                [time(10, 30, 15, 123), time(11, 0, 45)],
                ["10:30"],
                False,
                [time(10, 30, 15, 123), time(11, 0, 45)],
                [time(10, 30)],
            ),
            # Time value + string series: the series is parsed into datetime.time objects.
            (
                ["10:30:15", "11:00:45"],
                ["10:30"],
                True,
                [time(10, 30), time(11, 0)],
                [time(10, 30)],
            ),
            # Time value + string series + normalize_precision=False: still parsed, precision kept.
            (
                ["10:30:15", "11:00:45"],
                ["10:30"],
                False,
                [time(10, 30, 15), time(11, 0, 45)],
                [time(10, 30)],
            ),
            # Time value + time series containing a null: the null is preserved rather than raising.
            (
                [time(10, 30, 15), None, time(11, 0)],
                ["10:30"],
                True,
                [time(10, 30), None, time(11, 0)],
                [time(10, 30)],
            ),
            # Time value + string series containing an entry that is not a time: that entry becomes null.
            (
                ["10:30", "not a time"],
                ["10:30"],
                True,
                [time(10, 30), None],
                [time(10, 30)],
            ),
            # Date string value + datetime series: both coerced to datetime.date objects.
            (
                [datetime(2024, 1, 1, 12, 0), datetime(2024, 2, 1, 0, 0)],
                ["2024-01-01", "2024-02-01"],
                False,
                [date(2024, 1, 1), date(2024, 2, 1)],
                [date(2024, 1, 1), date(2024, 2, 1)],
            ),
            # ISO datetime range value + datetime series: both compared as pd.Timestamp (series unchanged).
            (
                [datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 14, 30)],
                ["2024-01-01T09:00", "2024-01-02T15:00"],
                False,
                [datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 14, 30)],
                [datetime(2024, 1, 1, 9, 0), datetime(2024, 1, 2, 15, 0)],
            ),
            # Mixed precision: date-only END is padded to end-of-day (23:59:59) so the last day is inclusive.
            (
                [datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 14, 30)],
                ["2024-01-01T09:00", "2024-01-02"],
                False,
                [datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 14, 30)],
                [datetime(2024, 1, 1, 9, 0), datetime(2024, 1, 2, 23, 59, 59)],
            ),
            # Mixed precision: date-only START is padded to start-of-day (00:00:00).
            (
                [datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 14, 30)],
                ["2024-01-01", "2024-01-02T15:00"],
                False,
                [datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 14, 30)],
                [datetime(2024, 1, 1, 0, 0, 0), datetime(2024, 1, 2, 15, 0)],
            ),
            # Single ISO datetime value + normalize_precision=True with HH:MM input:
            # floors microseconds AND seconds off the series.
            (
                [datetime(2024, 1, 1, 10, 0, 15, 500), datetime(2024, 1, 1, 10, 30)],
                ["2024-01-01T10:00"],
                True,
                [datetime(2024, 1, 1, 10, 0, 0), datetime(2024, 1, 1, 10, 30, 0)],
                [datetime(2024, 1, 1, 10, 0)],
            ),
            # Single ISO datetime value + normalize_precision=True with HH:MM:SS input:
            # floors microseconds ONLY off the series (seconds are kept).
            (
                [datetime(2024, 1, 1, 10, 0, 15, 500), datetime(2024, 1, 1, 10, 30, 45)],
                ["2024-01-01T10:00:15"],
                True,
                [datetime(2024, 1, 1, 10, 0, 15), datetime(2024, 1, 1, 10, 30, 45)],
                [datetime(2024, 1, 1, 10, 0, 15)],
            ),
            # Non-temporal value + numerical series: unchanged.
            (
                [1, 2, 3],
                [1, 3],
                False,
                [1, 2, 3],
                [1, 3],
            ),
            # Non-temporal value + categorical series: unchanged.
            (
                ["a", "b", "c"],
                ["a", "c"],
                False,
                ["a", "b", "c"],
                ["a", "c"],
            ),
        ],
    )
    def test_coerce_temporal(self, data, value, normalize_precision, expected_series, expected_value):
        series = pd.Series(data)
        result_series, result_value = _coerce_temporal(series, value, normalize_precision=normalize_precision)
        assert list(result_series) == expected_series
        assert list(result_value) == expected_value

    def test_coerce_temporal_time_object_dtype_datetimes(self):
        """Datetimes sitting in an object column are coerced to datetime.time, like a datetime64 column."""
        series = pd.Series([datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 2, 11, 30)], dtype=object)
        result_series, result_value = _coerce_temporal(series, ["10:00", "11:30"])
        assert list(result_series) == [time(10, 0), time(11, 30)]
        assert list(result_value) == [time(10, 0), time(11, 30)]

    @pytest.mark.parametrize(
        "data, value, expected",
        [
            # Datetime column stored as ISO strings rather than datetime64
            (["2024-01-01T10:00", "2024-01-02T11:30"], ["2024-01-01T10:00"], [True, False]),
            # Space-separated strings, as read from a CSV
            (["2024-01-01 10:00:00", "2024-01-02 11:30:00"], ["2024-01-01 10:00:00"], [True, False]),
            # Nulls and non-datetime strings do not match and do not raise
            (["2024-01-01T10:00", None, "n/a"], ["2024-01-01T10:00"], [True, False, False]),
            # Entries in different time zones do not raise
            (
                [pd.Timestamp("2024-01-01T10:00", tz="UTC"), pd.Timestamp("2024-01-01T10:00", tz="Asia/Tokyo")],
                ["2024-01-01T10:00"],
                [False, False],
            ),
            # HH:MM input strips seconds from a string column too
            (
                ["2024-01-01T10:00:15", "2024-01-01T10:00:45", "2024-01-01T11:00:00"],
                ["2024-01-01T10:00"],
                [True, True, False],
            ),
        ],
    )
    def test_filter_isin_datetime_strings(self, data, value, expected):
        result = _filter_isin(pd.Series(data), value)
        pd.testing.assert_series_equal(result, pd.Series(expected))

    @pytest.mark.parametrize(
        "data, value, expected",
        [
            # Datetime column stored as ISO strings rather than datetime64
            (
                ["2024-01-01T09:00", "2024-01-01T12:00", "2024-01-02T09:00"],
                ["2024-01-01T08:00", "2024-01-01T13:00"],
                [True, True, False],
            ),
            # Space-separated strings, as read from a CSV
            (
                ["2024-01-01 09:00:00", "2024-01-01 12:00:00", "2024-01-02 09:00:00"],
                ["2024-01-01T08:00", "2024-01-01T13:00"],
                [True, True, False],
            ),
            # Nulls and non-datetime strings do not match and do not raise
            (["2024-01-01T09:00", None, "n/a"], ["2024-01-01T08:00", "2024-01-01T13:00"], [True, False, False]),
            # Entries in different time zones do not raise
            (
                [pd.Timestamp("2024-01-01T10:00", tz="UTC"), pd.Timestamp("2024-01-01T10:00", tz="Asia/Tokyo")],
                ["2024-01-01T08:00", "2024-01-01T13:00"],
                [False, False],
            ),
            # A range keeps the seconds of a string column, so an entry past an HH:MM end does not match
            (
                ["2024-01-01T10:00:15", "2024-01-01T10:30:45", "2024-01-01T11:00:00"],
                ["2024-01-01T10:00", "2024-01-01T10:30"],
                [True, False, False],
            ),
        ],
    )
    def test_filter_between_datetime_strings(self, data, value, expected):
        result = _filter_between(pd.Series(data), value)
        pd.testing.assert_series_equal(result, pd.Series(expected))

    def test_coerce_temporal_datetime_tz_aware(self):
        """A tz-aware datetime series localizes the (naive) typed values to the series's timezone."""
        series = pd.Series(pd.to_datetime(["2024-01-01T10:00", "2024-01-02T14:30"]).tz_localize("US/Eastern"))
        _, value = _coerce_temporal(series, ["2024-01-01T09:00", "2024-01-02T15:00"])
        assert all(v.tz is not None and str(v.tz) == "US/Eastern" for v in value)
        assert value == [
            pd.Timestamp("2024-01-01T09:00", tz="US/Eastern"),
            pd.Timestamp("2024-01-02T15:00", tz="US/Eastern"),
        ]

    def test_coerce_temporal_datetime_tz_aware_dst_transition(self):
        """A wall-clock time inside a DST spring-forward gap is shifted forward instead of raising."""
        series = pd.Series(pd.to_datetime(["2024-03-10T00:00"]).tz_localize("US/Eastern"))
        # 2024-03-10 02:30 does not exist in US/Eastern (clocks jump 02:00 -> 03:00).
        _, value = _coerce_temporal(series, ["2024-03-10T02:30", "2024-03-10T05:00"])
        assert value[0] == pd.Timestamp("2024-03-10T03:00", tz="US/Eastern")


class TestFilterStaticMethods:
    """Tests static methods of the Filter class."""

    @pytest.mark.parametrize(
        "data_columns, expected",
        [
            ([[]], []),
            ([["A", "B", "A"]], ["A", "B"]),
            ([[1, 2, 1]], [1, 2]),
            ([[1.1, 2.2, 1.1]], [1.1, 2.2]),
            ([[1990, 2025, 1990]], [1990, 2025]),
            (
                [
                    [
                        datetime(2024, 1, 1),
                        datetime(2024, 1, 2),
                        datetime(2024, 1, 1),
                    ]
                ],
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 1, 2),
                ],
            ),
            (
                [[datetime(2024, 1, 1, 10, 0), datetime(2024, 1, 1, 11, 0), datetime(2024, 1, 1, 10, 0)]],
                [
                    datetime(2024, 1, 1, 10, 0),
                    datetime(2024, 1, 1, 11, 0),
                ],
            ),
            (
                [
                    [
                        time(10, 10, 10),
                        time(20, 20, 20),
                        time(10, 10, 10),
                    ],
                ],
                [
                    time(10, 10, 10),
                    time(20, 20, 20),
                ],
            ),
            ([[], []], []),
            ([["A"], []], ["A"]),
            ([[], ["A"]], ["A"]),
            ([["A"], ["B"]], ["A", "B"]),
            ([["A", "B"], ["B", "C"]], ["A", "B", "C"]),
        ],
    )
    def test_get_options(self, data_columns, expected):
        """Check that the options are correctly set.

        Does not apply to boolean selectors as the options are always set to True/False.
        """
        targeted_data = pd.DataFrame({f"target_{i}": pd.Series(data) for i, data in enumerate(data_columns)})
        result = Filter._get_options(targeted_data)
        assert result == expected

    @pytest.mark.parametrize(
        "data_columns, current_value, expected",
        [
            ([[]], None, []),
            ([[]], "A", ["A"]),
            ([[]], ["A", "B"], ["A", "B"]),
            ([["A"]], "B", ["A", "B"]),
            ([["A"]], ["B", "C"], ["A", "B", "C"]),
            ([[1]], 2, [1, 2]),
            ([[1]], [2, 3], [1, 2, 3]),
            ([[1990]], 2025, [1990, 2025]),
            ([[1990]], [2015, 2025], [1990, 2015, 2025]),
            ([[1.1]], 2.2, [1.1, 2.2]),
            ([[1.1]], [2.2, 3.3], [1.1, 2.2, 3.3]),
            (
                [
                    [
                        datetime(2024, 1, 1),
                    ]
                ],
                "2024-01-02",
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 1, 2),
                ],
            ),
            (
                [
                    [
                        datetime(2024, 1, 1),
                    ]
                ],
                [
                    "2024-01-02",
                    "2024-01-03",
                ],
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 1, 2),
                    datetime(2024, 1, 3),
                ],
            ),
            (
                [
                    [
                        datetime(2024, 1, 1, 10, 0),
                    ]
                ],
                "2024-01-02",
                [
                    datetime(2024, 1, 1, 10, 0),
                    datetime(2024, 1, 2),
                ],
            ),
            (
                [
                    [
                        datetime(2024, 1, 1, 10, 0),
                    ]
                ],
                [
                    "2024-01-02",
                    "2024-01-03",
                ],
                [
                    datetime(2024, 1, 1, 10, 0),
                    datetime(2024, 1, 2),
                    datetime(2024, 1, 3),
                ],
            ),
            (
                [
                    [
                        pd.Timestamp("2024-01-01", tz="US/Eastern"),
                    ]
                ],
                [
                    "2024-01-02",
                    "2024-01-03",
                ],
                [
                    datetime(2024, 1, 1),
                    datetime(2024, 1, 2),
                    datetime(2024, 1, 3),
                ],
            ),
        ],
    )
    def test_get_options_with_current_value(self, data_columns, current_value, expected):
        """Check that the options are correctly set with current value.

        Does not apply to boolean selectors as the options are always set to True/False.
        """
        targeted_data = pd.DataFrame({f"target_{i}": pd.Series(data) for i, data in enumerate(data_columns)})
        result = Filter._get_options(targeted_data, current_value)
        assert result == expected

    @pytest.mark.parametrize(
        "data_columns, expected",
        [
            ([[1, 2, 1]], (1, 2)),
            ([[1990, 2025, 1990]], (1990, 2025)),
            ([[1.1, 2.2, 1.1]], (1.1, 2.2)),
            (
                [
                    [
                        datetime(2024, 1, 1),
                        datetime(2024, 1, 2),
                        datetime(2024, 1, 1),
                    ]
                ],
                (
                    datetime(2024, 1, 1),
                    datetime(2024, 1, 2),
                ),
            ),
            (
                [
                    [
                        datetime(2024, 1, 1, 10, 0),
                        datetime(2024, 1, 1, 11, 0),
                        datetime(2024, 1, 1, 10, 0),
                    ]
                ],
                (
                    datetime(2024, 1, 1, 10, 0, 0),
                    datetime(2024, 1, 1, 11, 0, 0),
                ),
            ),
            (
                [
                    [
                        time(10, 10, 10),
                        time(20, 20, 20),
                        time(10, 10, 10),
                    ]
                ],
                (
                    time(10, 10, 10),
                    time(20, 20, 20),
                ),
            ),
            ([[1], []], (1, 1)),
            ([[1, 2], []], (1, 2)),
            ([[1, 2], [2, 3]], (1, 3)),
        ],
    )
    def test_get_min_max(self, data_columns, expected):
        targeted_data = pd.DataFrame({f"target_{i}": pd.Series(data) for i, data in enumerate(data_columns)})
        result = Filter._get_min_max(targeted_data)
        assert result == expected

    @pytest.mark.parametrize(
        "data_columns, current_value, expected",
        [
            ([[1, 2]], 3, (1, 3)),
            ([[1, 2]], [3, 4], (1, 4)),
            ([[1990]], 2025, (1990, 2025)),
            ([[1990]], [2015, 2025], (1990, 2025)),
            ([[1.1, 2.2]], 3.3, (1.1, 3.3)),
            ([[1.1, 2.2]], [3.3, 4.4], (1.1, 4.4)),
            (
                [
                    [
                        datetime(2024, 1, 1),
                        datetime(2024, 1, 2),
                    ]
                ],
                "2024-01-03",
                (
                    datetime(2024, 1, 1),
                    datetime(2024, 1, 3),
                ),
            ),
            (
                [
                    [
                        datetime(2024, 1, 1),
                        datetime(2024, 1, 2),
                    ]
                ],
                [
                    "2024-01-03",
                    "2024-01-04",
                ],
                (
                    datetime(2024, 1, 1),
                    datetime(2024, 1, 4),
                ),
            ),
            (
                [
                    [
                        datetime(2024, 1, 1, 10, 0),
                    ]
                ],
                "2024-01-02",
                (
                    datetime(2024, 1, 1, 10, 0),
                    datetime(2024, 1, 2),
                ),
            ),
            (
                [
                    [
                        datetime(2024, 1, 1, 10, 0),
                    ]
                ],
                [
                    "2024-01-02",
                    "2024-01-03",
                ],
                (
                    datetime(2024, 1, 1, 10, 0),
                    datetime(2024, 1, 3),
                ),
            ),
            (
                [
                    [
                        pd.Timestamp("2024-01-01", tz="US/Eastern"),
                        pd.Timestamp("2024-01-02", tz="US/Eastern"),
                    ]
                ],
                [
                    "2024-01-03",
                    "2024-01-04",
                ],
                (
                    datetime(2024, 1, 1),
                    datetime(2024, 1, 4),
                ),
            ),
            (
                [
                    [pd.Timestamp("2024-01-02T10:00", tz="UTC")],
                    [pd.Timestamp("2024-01-02T10:00", tz="Asia/Tokyo")],
                ],
                "2024-01-01",
                (
                    datetime(2024, 1, 1),
                    datetime(2024, 1, 2, 10, 0),
                ),
            ),
            ([[1], []], 2, (1, 2)),
            ([[1], []], [2, 3], (1, 3)),
            ([[1], [2]], 3, (1, 3)),
            ([[1], [2]], [3, 4], (1, 4)),
        ],
    )
    def test_get_min_max_with_current_value(self, data_columns, current_value, expected):
        targeted_data = pd.DataFrame({f"target_{i}": pd.Series(data) for i, data in enumerate(data_columns)})
        result = Filter._get_min_max(targeted_data, current_value)
        assert result == expected


class TestFilterInstantiation:
    """Tests model instantiation and the validators run at that time."""

    def test_create_filter_mandatory_only(self):
        filter = Filter(column="foo")
        assert filter.type == "filter"
        assert filter.column == "foo"
        assert filter.targets == []

    def test_create_filter_mandatory_and_optional(self):
        filter = Filter(
            id="filter_id",
            column="foo",
            targets=["scatter_chart", "bar_chart"],
            selector=vm.RadioItems(
                id="selector_id",
                title="Test Title",
                description=vm.Tooltip(id="tooltip-id", text="Test description", icon="info"),
            ),
            show_in_url=True,
        )

        assert filter.id == "filter_id"
        assert filter.type == "filter"
        assert filter.column == "foo"
        assert filter.targets == ["scatter_chart", "bar_chart"]
        assert isinstance(filter.selector, vm.RadioItems)
        assert filter.show_in_url is True
        assert isinstance(filter.selector.description, vm.Tooltip)
        assert filter._action_triggers == {"__default__": "selector_id.value"}
        assert filter._action_outputs == {
            "__default__": "selector_id.value",
            "selector": "filter_id.children",
            "title": "selector_id_title.children",
            "description": "tooltip-id-text.children",
        }
        assert filter._action_inputs == {"__default__": "selector_id.value"}

    def test_missing_id_for_url_control_warning_raised(self):
        with pytest.warns(
            UserWarning,
            match="`show_in_url=True` is set but no `id` was provided. "
            "Shareable URLs might be unreliable if your dashboard configuration changes in future. "
            "If you want to ensure that links continue working, set a fixed `id`.",
        ):
            Filter(column="column_numerical", show_in_url=True)


@pytest.mark.usefixtures("managers_column_only_exists_in_some")
class TestFilterCall:
    """Test Filter.__call__() method with target_to_data_frame and current_value inputs.

    Boolean selectors don't have dynamic behavior like other selectors, as their options are always set to True/False.
    """

    def test_filter_call_categorical_selector_valid(self, target_to_data_frame):
        filter = vm.Filter(
            column="column_categorical",
            targets=["column_categorical_exists_1", "column_categorical_exists_2"],
            selector=vm.Checklist(id="test_selector_id"),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        selector_build = filter(target_to_data_frame=target_to_data_frame, current_value=["c", "d"])["test_selector_id"]
        assert selector_build.options == [
            {"label": "a", "value": "a"},
            {"label": "b", "value": "b"},
            {"label": "c", "value": "c"},
            {"label": "d", "value": "d"},
        ]

    def test_filter_call_numerical_selector_valid(self, target_to_data_frame):
        filter = vm.Filter(
            column="column_numerical",
            targets=["column_numerical_exists_1", "column_numerical_exists_2"],
            selector=vm.Slider(range=True, id="test_selector_id"),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        selector_build = filter(target_to_data_frame=target_to_data_frame, current_value=[3, 4])["test_selector_id"]
        assert selector_build.min == 1
        assert selector_build.max == 4

    def test_filter_call_date_selector_valid(self, target_to_data_frame):
        filter = vm.Filter(
            column="column_date",
            targets=["column_date_exists_1", "column_date_exists_2"],
            selector=vm.DatePicker(id="test_selector_id"),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        selector_build = filter(target_to_data_frame=target_to_data_frame, current_value=["2024-01-03", "2024-01-04"])[
            "test_selector_id"
        ]
        assert selector_build.minDate == datetime(2024, 1, 1)
        assert selector_build.maxDate == datetime(2024, 1, 4)

    def test_filter_call_datetime_selector_valid(self, target_to_data_frame):
        filter = vm.Filter(
            column="column_datetime",
            targets=["column_datetime_exists_1", "column_datetime_exists_2"],
            selector=vm.DatePicker(id="test_selector_id"),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        selector_build = filter(target_to_data_frame=target_to_data_frame, current_value=["2024-01-03", "2024-01-04"])[
            "test_selector_id"
        ]
        assert selector_build.minDate == datetime(2024, 1, 1, 10, 0)
        assert selector_build.maxDate == datetime(2024, 1, 4)

    def test_filter_call_datetime_picker_selector_valid(self, target_to_data_frame):
        """Runtime rebuild updates the date portion's minDate/maxDate (coerced to plain dates)."""
        filter = vm.Filter(
            column="column_datetime",
            targets=["column_datetime_exists_1", "column_datetime_exists_2"],
            selector=vm.DateTimePicker(id="test_selector_id"),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        # current_value carries date-only ISO strings (the default shape) and its end date (2024-01-04) lies
        # beyond the data's own max (2024-01-03), so the bounds must widen to keep the selection valid.
        selector_build = filter(target_to_data_frame=target_to_data_frame, current_value=["2024-01-03", "2024-01-04"])
        date_start = selector_build["test_selector_id-date-start"]
        date_end = selector_build["test_selector_id-date-end"]
        assert date_start.minDate == date(2024, 1, 1)
        assert date_start.maxDate == date(2024, 1, 4)
        assert date_end.minDate == date(2024, 1, 1)
        assert date_end.maxDate == date(2024, 1, 4)

    def test_filter_call_datetime_picker_cleared_value(self, target_to_data_frame):
        """A fully-cleared current value must not crash; bounds fall back to the data's own min/max dates."""
        filter = vm.Filter(
            column="column_datetime",
            targets=["column_datetime_exists_1", "column_datetime_exists_2"],
            selector=vm.DateTimePicker(id="test_selector_id"),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        selector_build = filter(target_to_data_frame=target_to_data_frame, current_value=["", ""])
        date_start = selector_build["test_selector_id-date-start"]
        assert date_start.minDate == date(2024, 1, 1)
        assert date_start.maxDate == date(2024, 1, 3)

    @pytest.mark.parametrize("range_mode", [True, False])
    def test_filter_call_datetime_picker_reload_to_all_midnight(self, range_mode):
        """Reloading a datetime column to all-midnight values makes _validate_column_type report "date".

        That date<->datetime flip is value-based (same datetime64 dtype), not a schema change, so the reload
        must tolerate it rather than raising "has changed type from datetime to date".
        """
        filter = vm.Filter(
            column="column_datetime",
            targets=["column_datetime_exists_1", "column_datetime_exists_2"],
            selector=vm.DateTimePicker(id="test_selector_id", range=range_mode),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter._column_type == "datetime"

        all_midnight = {
            "column_datetime_exists_1": pd.DataFrame({"column_datetime": [datetime(2024, 1, 1), datetime(2024, 1, 2)]}),
            "column_datetime_exists_2": pd.DataFrame({"column_datetime": [datetime(2024, 1, 2), datetime(2024, 1, 5)]}),
        }
        current_value = ["2024-01-01", "2024-01-05"] if range_mode else "2024-01-01"
        selector_build = filter(target_to_data_frame=all_midnight, current_value=current_value)
        date_input = selector_build["test_selector_id-date-start" if range_mode else "test_selector_id-date"]
        assert date_input.minDate == date(2024, 1, 1)
        assert date_input.maxDate == date(2024, 1, 5)

    def test_filter_call_datetime_column_genuine_type_change_still_raises(self, target_to_data_frame):
        """Only the date<->datetime flip is tolerated; a real type change (datetime -> categorical) must still raise."""
        filter = vm.Filter(
            column="column_datetime",
            targets=["column_datetime_exists_1", "column_datetime_exists_2"],
            selector=vm.DateTimePicker(id="test_selector_id"),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        categorical_reload = {
            "column_datetime_exists_1": pd.DataFrame({"column_datetime": ["a", "b"]}),
            "column_datetime_exists_2": pd.DataFrame({"column_datetime": ["b", "c"]}),
        }
        with pytest.raises(ValueError, match=r"column_datetime has changed type from datetime to categorical\."):
            filter(target_to_data_frame=categorical_reload, current_value=["2024-01-01", "2024-01-05"])

    def test_filter_call_hierarchical_selector_valid(self):
        filter = vm.Filter(
            column=["column_hierarchical_parent", "column_hierarchical_leaf"],
            targets=["column_hierarchical_exists_1", "column_hierarchical_exists_2"],
            selector=vm.Cascader(id="test_selector_id", full_path=True),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()  # pre_build options = {"As": ["JP"], "Eu": ["DE", "FR"]}

        # Runtime data narrows to just As-JP; user still has "DE" selected.
        reload_data = {
            "column_hierarchical_exists_1": pd.DataFrame(
                {"column_hierarchical_parent": ["As"], "column_hierarchical_leaf": ["JP"]}
            ),
            "column_hierarchical_exists_2": pd.DataFrame(
                {"column_hierarchical_parent": ["As"], "column_hierarchical_leaf": ["JP"]}
            ),
        }
        selector_build = filter(target_to_data_frame=reload_data, current_value=[["Eu", "DE"]])["test_selector_id"]
        # The "Eu > DE" path is restored directly from current_value (it carries its own branch context).
        assert selector_build.options == {"As": ["JP"], "Eu": ["DE"]}

    def test_filter_call_hierarchical_selector_preserves_selection_across_reloads(self):
        filter = vm.Filter(
            column=["column_hierarchical_parent", "column_hierarchical_leaf"],
            targets=["column_hierarchical_exists_1", "column_hierarchical_exists_2"],
            selector=vm.Cascader(id="test_selector_id", full_path=True),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()  # pre_build options = {"As": ["JP"], "Eu": ["DE", "FR"]}

        # First reload: data introduces "IT" under Eu (user later picks it).
        data_with_it = {
            "column_hierarchical_exists_1": pd.DataFrame(
                {"column_hierarchical_parent": ["Eu"], "column_hierarchical_leaf": ["IT"]}
            ),
            "column_hierarchical_exists_2": pd.DataFrame(
                {"column_hierarchical_parent": ["Eu", "As"], "column_hierarchical_leaf": ["DE", "JP"]}
            ),
        }
        filter(target_to_data_frame=data_with_it, current_value=None)

        # Second reload: "IT" is gone from the data, but the user still has the "Eu > IT" path selected. Because
        # the value carries its full path, the selection is restored directly with no prev-options lookup.
        reverted_data = {
            "column_hierarchical_exists_1": pd.DataFrame(
                {"column_hierarchical_parent": ["Eu"], "column_hierarchical_leaf": ["DE"]}
            ),
            "column_hierarchical_exists_2": pd.DataFrame(
                {"column_hierarchical_parent": ["Eu", "As"], "column_hierarchical_leaf": ["FR", "JP"]}
            ),
        }
        selector_build = filter(target_to_data_frame=reverted_data, current_value=[["Eu", "IT"]])["test_selector_id"]

        assert selector_build.options == {"As": ["JP"], "Eu": ["DE", "FR", "IT"]}

    def test_filter_call_hierarchical_selector_preserves_selection_when_all_leaves_missing(self):
        filter = vm.Filter(
            column=["column_hierarchical_parent", "column_hierarchical_leaf"],
            targets=["column_hierarchical_exists_1", "column_hierarchical_exists_2"],
            selector=vm.Cascader(id="test_selector_id", full_path=True),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        missing_leaves = pd.DataFrame({"column_hierarchical_parent": ["Eu"], "column_hierarchical_leaf": [None]})
        reload_data = {
            "column_hierarchical_exists_1": missing_leaves,
            "column_hierarchical_exists_2": missing_leaves,
        }
        selector_build = filter(target_to_data_frame=reload_data, current_value=[["Eu", "DE"]])["test_selector_id"]
        assert selector_build.options == {"Eu": ["DE"]}

    def test_dynamic_filter_call_guard_component_is_true(self, target_to_data_frame):
        filter = vm.Filter(
            column="column_categorical",
            targets=["column_categorical_exists_1", "column_categorical_exists_2"],
            selector=vm.Dropdown(id="test_selector_id"),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        filter_call_obj = filter(target_to_data_frame=target_to_data_frame, current_value=["c", "d"])

        result_guard_component = filter_call_obj["test_selector_id_guard_actions_chain"]
        expected_guard_component = dcc.Store(id="test_selector_id_guard_actions_chain", data=True)

        assert_component_equal(result_guard_component, expected_guard_component)

    def test_filter_call_column_is_changed(self, target_to_data_frame):
        filter = vm.Filter(
            column="column_categorical", targets=["column_categorical_exists_1", "column_categorical_exists_2"]
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        filter._column_type = "numerical"

        with pytest.raises(
            ValueError,
            match=r"column_categorical has changed type from numerical to categorical. "
            r"A filtered column cannot change type while the dashboard is running.",
        ):
            filter(target_to_data_frame=target_to_data_frame, current_value=["a", "b"])

    def test_filter_call_selected_column_not_found_in_target(self):
        filter = vm.Filter(column="column_categorical", targets=["column_categorical_exists_1"])
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        with pytest.raises(
            ValueError,
            match=r"Selected column column_categorical not found in dataframe for column_categorical_exists_1.",
        ):
            filter(target_to_data_frame={"column_categorical_exists_1": pd.DataFrame()}, current_value=["a", "b"])

    def test_filter_call_targeted_data_empty(self):
        filter = vm.Filter(column="column_categorical", targets=["column_categorical_exists_1"])
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        with pytest.raises(
            ValueError,
            match=r"Selected column column_categorical does not contain anything in any dataframe "
            r"for column_categorical_exists_1.",
        ):
            filter(
                target_to_data_frame={"column_categorical_exists_1": pd.DataFrame({"column_categorical": []})},
                current_value=["a", "b"],
            )


class TestFilterPreBuildMethod:
    def test_filter_not_in_page(self):
        with pytest.raises(
            ValueError, match=r"Control filter_id should be defined within Page.controls or Container.controls."
        ):
            vm.Filter(id="filter_id", column="column_numerical").pre_build()

    def test_targets_default_valid(self, managers_column_only_exists_in_some):
        # Core of tests is still interface level
        filter = vm.Filter(column="column_numerical")
        # Special case - need filter in the context of page in order to run filter.pre_build
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.targets == [
            "column_numerical_exists_1",
            "column_numerical_exists_2",
            "column_numerical_exists_empty",
        ]

    def test_targets_wrapped_filter_valid(self, managers_column_only_exists_in_some, MockControlWrapper):
        filter = vm.Filter(column="column_numerical")
        model_manager["test_page"].controls = [MockControlWrapper(control=filter)]
        filter.pre_build()

        assert filter.targets == [
            "column_numerical_exists_1",
            "column_numerical_exists_2",
            "column_numerical_exists_empty",
        ]

    def test_targets_specific_valid(self, managers_column_only_exists_in_some):
        filter = vm.Filter(column="column_numerical", targets=["column_numerical_exists_1"])
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.targets == ["column_numerical_exists_1"]

    def test_targets_specific_present_invalid(self, managers_column_only_exists_in_some):
        filter = vm.Filter(column="column_numerical", targets=["invalid_target"])
        model_manager["test_page"].controls = [filter]

        with pytest.raises(ValueError, match=r"Target invalid_target not found within the test_page."):
            filter.pre_build()

    def test_targets_default_invalid(self, managers_column_only_exists_in_some):
        filter = vm.Filter(column="invalid_choice")
        model_manager["test_page"].controls = [filter]

        with pytest.raises(
            ValueError,
            match=r"Selected column invalid_choice not found in any dataframe for column_numerical_exists_1, "
            "column_numerical_exists_2, column_numerical_exists_empty, column_categorical_exists_1, "
            r"column_categorical_exists_2.",
        ):
            filter.pre_build()

    def test_targets_specific_invalid(self, managers_column_only_exists_in_some):
        filter = vm.Filter(column="column_numerical", targets=["column_categorical_exists_1"])
        model_manager["test_page"].controls = [filter]

        with pytest.raises(
            ValueError,
            match=r"Selected column column_numerical not found in dataframe for column_categorical_exists_1.",
        ):
            filter.pre_build()

    def test_targets_empty(self, managers_column_only_exists_in_some):
        filter = vm.Filter(column="column_numerical", targets=["column_numerical_exists_empty"])
        model_manager["test_page"].controls = [filter]

        with pytest.raises(
            ValueError,
            match=r"Selected column column_numerical does not contain anything in any dataframe for "
            r"column_numerical_exists_empty.",
        ):
            filter.pre_build()

    @pytest.mark.parametrize(
        "filtered_column, expected_column_type",
        [
            ("column_numerical", "numerical"),
            ("column_categorical", "categorical"),
            ("column_boolean", "boolean"),
            ("column_date", "date"),
            ("column_datetime", "datetime"),
            ("column_time", "time"),
        ],
    )
    def test_column_type(self, filtered_column, expected_column_type, managers_column_only_exists_in_some):
        filter = vm.Filter(column=filtered_column)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter._column_type == expected_column_type

    @pytest.mark.parametrize(
        "filtered_column, expected_selector",
        [
            ("column_numerical", vm.Slider),
            ("column_categorical", vm.Dropdown),
            ("column_boolean", vm.Switch),
            ("column_date", vm.DatePicker),
            ("column_datetime", vm.DatePicker),
            ("column_time", vm.TimePicker),
            (["column_hierarchical_parent", "column_hierarchical_leaf"], vm.Cascader),
        ],
    )
    def test_selector_default_selector(self, filtered_column, expected_selector, managers_column_only_exists_in_some):
        filter = vm.Filter(column=filtered_column)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert isinstance(filter.selector, expected_selector)

    def test_numerical_default_selector_is_range(self, managers_column_only_exists_in_some):
        # Numerical columns default to a range slider (Slider(range=True)).
        filter = vm.Filter(column="column_numerical")
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert isinstance(filter.selector, vm.Slider)
        assert filter.selector.range is True

    @pytest.mark.parametrize("filtered_column", ["country", "year", "lifeExp"])
    def test_selector_specific_selector(self, filtered_column, managers_one_page_two_graphs):
        filter = vm.Filter(column=filtered_column, selector=vm.RadioItems(title="Title"))
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert isinstance(filter.selector, vm.RadioItems)
        assert filter.selector.title == "Title"

    @pytest.mark.parametrize(
        "filtered_column, selector",
        [
            # categorical column - categorical selectors
            ("column_categorical", vm.Dropdown),
            ("column_categorical", vm.RadioItems),
            ("column_categorical", vm.Checklist),
            # numerical column - numerical + categorical selectors
            ("column_numerical", vm.Slider),
            ("column_numerical", vm.Dropdown),
            ("column_numerical", vm.RadioItems),
            ("column_numerical", vm.Checklist),
            # Covers numerical columns with 0/1 data. See detailed comment in filter.py
            # on disallowing boolean selectors for numerical columns.
            ("column_numerical", vm.Switch),
            # boolean column - boolean + categorical selectors
            ("column_boolean", vm.Switch),
            ("column_boolean", vm.Dropdown),
            ("column_boolean", vm.RadioItems),
            ("column_boolean", vm.Checklist),
            # date column - date + categorical selectors
            ("column_date", vm.DatePicker),
            ("column_date", vm.Dropdown),
            ("column_date", vm.RadioItems),
            ("column_date", vm.Checklist),
            # datetime column - date + time + datetime selectors only (categorical selectors fail because
            # non-midnight Timestamps and time objects are not accepted as Dropdown options).
            ("column_datetime", vm.DatePicker),
            ("column_datetime", vm.TimePicker),
            ("column_datetime", vm.DateTimePicker),
            # time column - time selectors only (same reason as datetime).
            ("column_time", vm.TimePicker),
            # hierarchical columns - hierarchical selectors only
            (["column_hierarchical_parent", "column_hierarchical_leaf"], vm.Cascader),
        ],
    )
    def test_allowed_selectors_per_column_type(self, filtered_column, selector, managers_column_only_exists_in_some):
        # Pin the Cascader to leaf mode (full_path=False) so this allowed-selectors check stays focused on the selector
        # type rather than the selection mode; the other selectors take no such argument.
        selector_kwargs = {"full_path": False} if selector is vm.Cascader else {}
        filter = vm.Filter(column=filtered_column, selector=selector(**selector_kwargs))
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert isinstance(filter.selector, selector)

    @pytest.mark.parametrize(
        "filtered_column, selector, selector_name, column_type",
        [
            # categorical column
            ("column_categorical", vm.Slider, "Slider", "categorical"),
            ("column_categorical", vm.DatePicker, "DatePicker", "categorical"),
            ("column_categorical", vm.TimePicker, "TimePicker", "categorical"),
            # Also disallowed for categorical binary columns such as Off/On etc.
            ("column_categorical", vm.Switch, "Switch", "categorical"),
            ("column_categorical", vm.DateTimePicker, "DateTimePicker", "categorical"),
            # numerical column
            ("column_numerical", vm.DatePicker, "DatePicker", "numerical"),
            ("column_numerical", vm.TimePicker, "TimePicker", "numerical"),
            ("column_numerical", vm.DateTimePicker, "DateTimePicker", "numerical"),
            # boolean column
            ("column_boolean", vm.Slider, "Slider", "boolean"),
            ("column_boolean", vm.DatePicker, "DatePicker", "boolean"),
            ("column_boolean", vm.TimePicker, "TimePicker", "boolean"),
            ("column_boolean", vm.DateTimePicker, "DateTimePicker", "boolean"),
            # date column
            ("column_date", vm.Slider, "Slider", "date"),
            ("column_date", vm.Switch, "Switch", "date"),
            ("column_date", vm.TimePicker, "TimePicker", "date"),
            ("column_date", vm.DateTimePicker, "DateTimePicker", "date"),
            # datetime column
            ("column_datetime", vm.Slider, "Slider", "datetime"),
            ("column_datetime", vm.Switch, "Switch", "datetime"),
            # time column
            ("column_time", vm.Slider, "Slider", "time"),
            ("column_time", vm.Switch, "Switch", "time"),
            ("column_time", vm.DatePicker, "DatePicker", "time"),
            ("column_time", vm.DateTimePicker, "DateTimePicker", "time"),
        ],
    )
    def test_disallowed_selectors_per_column_type(
        self, filtered_column, selector, selector_name, column_type, managers_column_only_exists_in_some
    ):
        filter = vm.Filter(column=filtered_column, selector=selector())
        model_manager["test_page"].controls = [filter]
        with pytest.raises(
            ValueError,
            match=f"Chosen selector {selector_name} is not compatible with {column_type} column '{filtered_column}'.",
        ):
            filter.pre_build()

    @pytest.mark.parametrize(
        "targets",
        [
            ["column_numerical", "column_date"],
            ["column_numerical", "column_datetime"],
            ["column_numerical", "column_time"],
            ["column_numerical", "column_categorical"],
            ["column_date", "column_categorical"],
            ["column_datetime", "column_categorical"],
            ["column_time", "column_categorical"],
            ["column_boolean", "column_date"],
            ["column_boolean", "column_datetime"],
            ["column_boolean", "column_time"],
            ["column_boolean", "column_categorical"],
            ["column_date", "column_time"],
            ["column_datetime", "column_time"],
        ],
    )
    def test_validate_column_type(self, targets, managers_column_different_type):
        filter = vm.Filter(column="shared_column", targets=targets)
        model_manager["test_page"].controls = [filter]
        with pytest.raises(
            ValueError,
            match=r"Inconsistent types detected in column shared_column.",
        ):
            filter.pre_build()

    @pytest.mark.usefixtures("managers_one_page_two_graphs")
    def test_filter_is_not_dynamic(self):
        filter = vm.Filter(column="continent")
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        # Filter is not dynamic because it does not target a figure that uses dynamic data
        assert not filter._dynamic
        assert not filter.selector._dynamic

    @pytest.mark.usefixtures("managers_one_page_two_graphs_with_dynamic_data")
    @pytest.mark.parametrize(
        "test_column, test_selector",
        [
            ("continent", vm.Checklist()),
            ("continent", vm.Dropdown()),
            ("continent", vm.RadioItems()),
            ("pop", vm.Slider()),
            ("pop", vm.Slider(range=True)),
            ("year", vm.DatePicker()),
            (["continent", "country"], vm.Cascader(full_path=False)),
        ],
    )
    def test_filter_is_dynamic_with_dynamic_selectors(
        self, test_column, test_selector, gapminder_dynamic_first_n_last_n_function
    ):
        data_manager["gapminder_dynamic_first_n_last_n"] = gapminder_dynamic_first_n_last_n_function
        filter = vm.Filter(column=test_column, selector=test_selector)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        # Filter is dynamic because it targets a figure that uses dynamic data
        assert filter._dynamic
        assert filter.selector._dynamic

    @pytest.mark.usefixtures("managers_one_page_two_graphs_with_dynamic_data")
    @pytest.mark.parametrize(
        "test_column ,test_selector",
        [
            ("continent", vm.Checklist(options=["Africa", "Europe"])),
            ("continent", vm.Dropdown(options=["Africa", "Europe"])),
            ("continent", vm.RadioItems(options=["Africa", "Europe"])),
            ("pop", vm.Slider(min=10**6)),
            ("pop", vm.Slider(max=10**7)),
            ("pop", vm.Slider(min=10**6, max=10**7)),
            ("pop", vm.Slider(range=True, min=10**6)),
            ("pop", vm.Slider(range=True, max=10**7)),
            ("pop", vm.Slider(range=True, min=10**6, max=10**7)),
            ("year", vm.DatePicker(min="2002-01-01")),
            ("year", vm.DatePicker(max="2007-01-01")),
            ("year", vm.DatePicker(min="2002-01-01", max="2007-01-01")),
        ],
    )
    def test_filter_is_not_dynamic_with_options_min_max_specified(
        self, test_column, test_selector, gapminder_dynamic_first_n_last_n_function
    ):
        data_manager["gapminder_dynamic_first_n_last_n"] = gapminder_dynamic_first_n_last_n_function
        filter = vm.Filter(column=test_column, selector=test_selector)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert not filter._dynamic
        assert not filter.selector._dynamic

    @pytest.mark.parametrize("test_selector", [vm.DateTimePicker(), vm.DateTimePicker(range=False)])
    def test_filter_datetime_picker_is_dynamic(self, test_selector, managers_datetime_dynamic_data):
        """A DateTimePicker on a dynamic datetime column is dynamic (its date portion tracks the data)."""
        filter = vm.Filter(column="column_datetime", selector=test_selector)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter._dynamic
        assert filter.selector._dynamic

    @pytest.mark.parametrize(
        "test_selector",
        [
            vm.DateTimePicker(min="2024-01-01"),
            vm.DateTimePicker(max="2024-01-03"),
            vm.DateTimePicker(min="2024-01-01", max="2024-01-03"),
        ],
    )
    def test_filter_datetime_picker_is_not_dynamic_with_min_max_specified(
        self, test_selector, managers_datetime_dynamic_data
    ):
        """Manually setting min or max opts a DateTimePicker out of dynamic behavior, like DatePicker."""
        filter = vm.Filter(column="column_datetime", selector=test_selector)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert not filter._dynamic
        assert not filter.selector._dynamic

    @pytest.mark.parametrize("test_selector", [vm.TimePicker(), vm.TimePicker(range=False)])
    def test_filter_time_picker_is_never_dynamic(self, test_selector, managers_datetime_dynamic_data):
        """A TimePicker stays static even on dynamic data: a time-of-day has no min/max bounds to derive."""
        filter = vm.Filter(column="column_datetime", selector=test_selector)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert not filter._dynamic
        assert not filter.selector._dynamic

    @pytest.mark.parametrize("selector", [vm.Slider, functools.partial(vm.Slider, range=True)])
    def test_numerical_min_max_default(self, selector, gapminder, managers_one_page_two_graphs):
        filter = vm.Filter(column="lifeExp", selector=selector())
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.min == gapminder.lifeExp.min()
        assert filter.selector.max == gapminder.lifeExp.max()

    def test_numerical_min_max_different_column_lengths(self, gapminder, managers_column_only_exists_in_some):
        filter = vm.Filter(column="column_numerical", selector=vm.Slider())
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.min == 1
        assert filter.selector.max == 2

    def test_temporal_min_max_default(self, gapminder, managers_one_page_two_graphs):
        filter = vm.Filter(column="year", selector=vm.DatePicker())
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.min == gapminder.year.min().to_pydatetime().date()
        assert filter.selector.max == gapminder.year.max().to_pydatetime().date()

    @pytest.mark.parametrize("selector", [vm.Slider, functools.partial(vm.Slider, range=True)])
    @pytest.mark.parametrize("min, max", [(3, 5), (0, 5), (-5, 0)])
    def test_numerical_min_max_specific(self, selector, min, max, managers_one_page_two_graphs):
        filter = vm.Filter(column="lifeExp", selector=selector(min=min, max=max))
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.min == min
        assert filter.selector.max == max

    def test_date_min_max_specific(self, managers_one_page_two_graphs):
        filter = vm.Filter(column="year", selector=vm.DatePicker(min="1952-01-01", max="2007-01-01"))
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.min == date(1952, 1, 1)
        assert filter.selector.max == date(2007, 1, 1)

    def test_datetime_min_max_default(self, managers_column_only_exists_in_some):
        """DateTimePicker min/max are populated from the datetime column as pure dates (date portion only)."""
        filter = vm.Filter(column="column_datetime", selector=vm.DateTimePicker())
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        # column_datetime spans 2024-01-01 10:00 .. 2024-01-02 11:00 across the two graphs.
        assert filter.selector.min == date(2024, 1, 1)
        assert filter.selector.max == date(2024, 1, 2)

    def test_datetime_min_max_specific(self, managers_column_only_exists_in_some):
        filter = vm.Filter(column="column_datetime", selector=vm.DateTimePicker(min="1952-01-01", max="2007-01-01"))
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.min == date(1952, 1, 1)
        assert filter.selector.max == date(2007, 1, 1)

    @pytest.mark.parametrize(
        "range, expected_value",
        [
            # Default value uses date-only ISO strings derived from min/max, so the inline time shows cleared.
            (True, ["1952-01-01", "2007-01-01"]),
            (False, "1952-01-01"),
        ],
    )
    def test_datetime_default_value(self, range, expected_value, managers_column_only_exists_in_some):
        filter = vm.Filter(
            column="column_datetime", selector=vm.DateTimePicker(min="1952-01-01", max="2007-01-01", range=range)
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.value == expected_value

    @pytest.mark.parametrize("selector", [vm.Checklist, vm.Dropdown, vm.RadioItems])
    def test_categorical_options_default(self, selector, gapminder, managers_one_page_two_graphs):
        filter = vm.Filter(column="continent", selector=selector())
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.options == sorted(set(gapminder["continent"]))

    def test_categorical_options_different_column_lengths(self, gapminder, managers_column_only_exists_in_some):
        filter = vm.Filter(column="column_categorical", selector=vm.Checklist())
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.options == ["a", "b"]

    @pytest.mark.parametrize("selector", [vm.Checklist, vm.Dropdown, vm.RadioItems])
    def test_categorical_options_specific(self, selector, managers_one_page_two_graphs):
        filter = vm.Filter(column="continent", selector=selector(options=["Africa", "Europe"]))
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter.selector.options == ["Africa", "Europe"]

    @pytest.mark.parametrize(
        "filtered_column, selector, filter_function, expected_targets",
        [
            (
                "column_numerical",
                None,
                _filter_between,
                ["column_numerical_exists_1", "column_numerical_exists_2", "column_numerical_exists_empty"],
            ),
            ("column_categorical", None, _filter_isin, ["column_categorical_exists_1", "column_categorical_exists_2"]),
            ("column_boolean", None, _filter_isin, ["column_boolean_exists_1", "column_boolean_exists_2"]),
            ("column_date", None, _filter_between, ["column_date_exists_1", "column_date_exists_2"]),
            ("column_date", vm.DatePicker(), _filter_between, ["column_date_exists_1", "column_date_exists_2"]),
            ("column_date", vm.DatePicker(range=False), _filter_isin, ["column_date_exists_1", "column_date_exists_2"]),
            (
                "column_datetime",
                vm.DatePicker(),
                _filter_between,
                ["column_datetime_exists_1", "column_datetime_exists_2"],
            ),
            (
                "column_datetime",
                vm.TimePicker(),
                _filter_between,
                ["column_datetime_exists_1", "column_datetime_exists_2"],
            ),
            (
                "column_datetime",
                vm.TimePicker(range=False),
                _filter_isin,
                ["column_datetime_exists_1", "column_datetime_exists_2"],
            ),
            (
                "column_datetime",
                vm.DateTimePicker(),
                _filter_between,
                ["column_datetime_exists_1", "column_datetime_exists_2"],
            ),
            (
                "column_datetime",
                vm.DateTimePicker(range=False),
                _filter_isin,
                ["column_datetime_exists_1", "column_datetime_exists_2"],
            ),
            ("column_time", vm.TimePicker(), _filter_between, ["column_time_exists_1", "column_time_exists_2"]),
            (
                "column_time",
                vm.TimePicker(range=False),
                _filter_isin,
                ["column_time_exists_1", "column_time_exists_2"],
            ),
            (
                ["column_hierarchical_parent", "column_hierarchical_leaf"],
                vm.Cascader(full_path=True),
                _filter_hierarchical_isin,
                ["column_hierarchical_exists_1", "column_hierarchical_exists_2"],
            ),
        ],
    )
    def test_set_actions(
        self, filtered_column, selector, filter_function, expected_targets, managers_column_only_exists_in_some
    ):
        filter = vm.Filter(column=filtered_column, selector=selector)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        [default_action] = filter.selector.actions

        # The default action just refreshes the targets; the filtering logic (function + column) lives on the model.
        assert isinstance(default_action, update_targets)
        assert default_action.id == f"__filter_action_{filter.id}"
        assert default_action.targets == expected_targets
        # The hierarchical filter binds `multi` into its filter function via functools.partial, so unwrap it.
        actual_filter_function = filter._filter_function
        if isinstance(actual_filter_function, functools.partial):
            actual_filter_function = actual_filter_function.func
        assert actual_filter_function == filter_function
        # Hierarchical filters match the full path, so the model carries every path column (in order).
        assert filter._filter_column == filtered_column

    # TODO: Add tests for custom temporal and categorical selectors too. Probably inside the conftest file and reused in
    #       all other tests. Also add tests for the custom selector that is an entirely new component and adjust docs.
    # This test does add_type so ideally we would clean up after this to restore vizro.models to its previous state.
    # This is difficult to fix fully by un-importing vizro.models though, since we use `import vizro.models as vm` - see
    # https://stackoverflow.com/questions/437589/how-do-i-unload-reload-a-python-module.
    def test_numerical_custom_selector(self, gapminder, managers_one_page_two_graphs):
        class RangeSliderNonCross(vm.Slider):
            """Custom numerical multi-selector `RangeSliderNonCross` to be provided to `Filter`."""

            type: Literal["range_slider_non_cross"] = "range_slider_non_cross"

            def build(self):
                range_slider_build_obj = super().build()
                range_slider_build_obj[self.id].allowCross = False
                return range_slider_build_obj

        filtered_column = "lifeExp"
        selector = RangeSliderNonCross
        vm.Filter.add_type("selector", selector)

        filter = vm.Filter(column=filtered_column, selector=selector(range=True))
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        assert isinstance(filter.selector, selector)
        assert filter.selector.title == filtered_column.title()
        assert filter.selector.min == gapminder.lifeExp.min()
        assert filter.selector.max == gapminder.lifeExp.max()

        [default_action] = filter.selector.actions

        assert isinstance(default_action, update_targets)
        assert default_action.id == f"__filter_action_{filter.id}"
        assert default_action.targets == ["scatter_chart", "bar_chart"]

    @pytest.mark.usefixtures("managers_one_page_container_controls")
    def test_container_filter_default_targets(self):
        filter = model_manager["container_filter"]
        filter.pre_build()

        assert filter.targets == ["scatter_chart"]

    @pytest.mark.usefixtures("managers_one_page_container_controls")
    def test_container_wrapped_filter_default_targets(self, MockControlWrapper):
        filter = vm.Filter(column="continent")
        model_manager["test_container"].controls = [MockControlWrapper(control=filter)]
        filter.pre_build()

        assert filter.targets == ["scatter_chart"]

    @pytest.mark.usefixtures("managers_one_page_container_controls_invalid")
    def test_container_filter_targets_specific_invalid(self):
        filter = model_manager["container_filter"]
        with pytest.raises(
            ValueError,
            match="Target bar_chart not found within the container_1",
        ):
            filter.pre_build()

    def test_set_custom_action(self, managers_one_page_two_graphs, identity_action_function):
        action_function = identity_action_function()
        custom_action = vm.Action(function=action_function)

        filter = vm.Filter(
            column="country",
            selector=vm.RadioItems(
                actions=[custom_action],
            ),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        assert filter.selector.actions == [custom_action]

    def test_set_empty_actions(self, managers_one_page_two_graphs):
        # Explicitly empty actions opts out of the default "refresh on change" action, so it must not be overwritten
        # with the default update_targets action. The filter value is still applied whenever its targets are refreshed.
        filter = vm.Filter(column="country", selector=vm.RadioItems(actions=[]))
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        assert filter.selector.actions == []

    def test_set_empty_actions_from_dict(self, managers_one_page_two_graphs):
        # The same opt-out must be honored through dict/YAML config where `actions: []` is given explicitly.
        filter = vm.Filter(column="country", selector={"type": "radio_items", "actions": []})
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        assert filter.selector.actions == []

    def test_set_none_actions(self, managers_one_page_two_graphs):
        # actions=None is equivalent to actions=[]: it also opts out of the default "refresh on change" action.
        filter = vm.Filter(column="country", selector=vm.RadioItems(actions=None))
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        assert filter.selector.actions == []

    def test_set_none_actions_from_dict(self, managers_one_page_two_graphs):
        # The same opt-out must be honored through dict/YAML config where `actions: null` is given explicitly.
        filter = vm.Filter(column="country", selector={"type": "radio_items", "actions": None})
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        assert filter.selector.actions == []

    def test_target_control_sync_actions(self, managers_one_page_two_graphs):
        # A Filter can target another control (a Filter or Parameter) to keep it in sync. The control target is
        # extracted out of self.targets and turned into a `set_controls` action that runs *before* the default
        # `update_targets` action so the synced value is applied first.
        target_filter = vm.Filter(id="target_filter", column="continent", selector=vm.Checklist())
        source_filter = vm.Filter(id="source_filter", column="continent", targets=["target_filter", "scatter_chart"])
        model_manager["test_page"].controls = [target_filter, source_filter]
        target_filter.pre_build()
        source_filter.pre_build()

        # The control target is removed from self.targets, leaving only the figure target.
        assert source_filter.targets == ["scatter_chart"]

        set_controls_action, update_targets_action = source_filter.selector.actions
        assert isinstance(set_controls_action, set_controls)
        # A single set_controls targets all synced controls (here just one), as a list.
        assert set_controls_action.controls == ["target_filter"]
        assert set_controls_action.value is None
        assert isinstance(update_targets_action, update_targets)
        assert update_targets_action.id == "__filter_action_source_filter"
        assert update_targets_action.targets == ["scatter_chart"]

    def test_target_control_duplicate_ids_deduplicated(self, managers_one_page_two_graphs):
        # A control listed more than once as a target must only generate a single set_controls sync action (the
        # duplicate is redundant), while the figure target is preserved.
        target_filter = vm.Filter(id="target_filter", column="continent", selector=vm.Checklist())
        source_filter = vm.Filter(
            id="source_filter", column="continent", targets=["target_filter", "target_filter", "scatter_chart"]
        )
        model_manager["test_page"].controls = [target_filter, source_filter]
        target_filter.pre_build()
        source_filter.pre_build()

        assert source_filter.targets == ["scatter_chart"]
        set_controls_actions = [action for action in source_filter.selector.actions if isinstance(action, set_controls)]
        assert len(set_controls_actions) == 1
        # The duplicate is collapsed inside the single set_controls action's (de-duplicated) controls list.
        assert set_controls_actions[0].controls == ["target_filter"]

    def test_target_control_only_falls_back_to_all_figures(self, managers_one_page_two_graphs):
        # When a Filter targets *only* another control, the figure targets fall back to all figures on the page that
        # contain the column, exactly as if no targets were provided - but the sync set_controls action is still added.
        target_filter = vm.Filter(id="target_filter", column="continent", selector=vm.Checklist())
        source_filter = vm.Filter(id="source_filter", column="continent", targets=["target_filter"])
        model_manager["test_page"].controls = [target_filter, source_filter]
        target_filter.pre_build()
        source_filter.pre_build()

        assert source_filter.targets == ["scatter_chart", "bar_chart"]
        set_controls_action, update_targets_action = source_filter.selector.actions
        assert isinstance(set_controls_action, set_controls)
        assert set_controls_action.controls == ["target_filter"]
        assert isinstance(update_targets_action, update_targets)
        assert update_targets_action.targets == ["scatter_chart", "bar_chart"]

    def test_target_control_ignored_with_explicit_actions_warns(
        self, managers_one_page_two_graphs, identity_action_function
    ):
        # A control target is synced by generating a default set_controls action on the selector. When the selector
        # has explicit actions, that default chain is skipped, so a control target listed in `targets` is stripped
        # without being synced. This must warn rather than silently do nothing.
        custom_action = vm.Action(function=identity_action_function())
        target_filter = vm.Filter(id="target_filter", column="continent", selector=vm.Checklist())
        source_filter = vm.Filter(
            id="source_filter",
            column="continent",
            targets=["target_filter", "scatter_chart"],
            selector=vm.RadioItems(actions=[custom_action]),
        )
        model_manager["test_page"].controls = [target_filter, source_filter]
        target_filter.pre_build()
        with pytest.warns(UserWarning, match=r"Control 'source_filter' lists control target\(s\) \['target_filter'\]"):
            source_filter.pre_build()

        # The control target is still stripped from targets; the user's explicit actions are left untouched.
        assert source_filter.targets == ["scatter_chart"]
        assert source_filter.selector.actions == [custom_action]

    def test_target_control_self_target_invalid(self, managers_one_page_two_graphs):
        # A control targeting itself would create a self-referential sync loop and is rejected.
        source_filter = vm.Filter(id="self_filter", column="continent", targets=["self_filter"])
        model_manager["test_page"].controls = [source_filter]
        with pytest.raises(ValueError, match=r"Control 'self_filter' cannot target itself. Remove 'self_filter' from"):
            source_filter.pre_build()

    def test_target_control_different_page_valid(self, gapminder):
        # A control can target a control on a *different* page: the target is extracted and a set_controls sync action
        # is generated. The cross-page value is carried through vizro_controls_store and applied when the target's
        # page is opened, so unlike a same-page target it does not need show_in_url.
        vm.Page(
            id="page_a",
            title="Page A",
            components=[vm.Graph(id="graph_a", figure=px.scatter(gapminder, x="lifeExp", y="gdpPercap"))],
            controls=[vm.Filter(id="filter_a", column="continent", targets=["filter_b"])],
        )
        vm.Page(
            id="page_b",
            title="Page B",
            components=[vm.Graph(id="graph_b", figure=px.scatter(gapminder, x="lifeExp", y="gdpPercap"))],
            controls=[vm.Filter(id="filter_b", column="continent")],
        )
        model_manager["filter_a"].pre_build()
        model_manager["filter_b"].pre_build()

        filter_a = model_manager["filter_a"]
        # The cross-page control target is stripped from targets (which fall back to the page's figures).
        assert "filter_b" not in filter_a.targets
        # A single set_controls sync action is generated for the cross-page target.
        set_controls_actions = [action for action in filter_a.selector.actions if isinstance(action, set_controls)]
        assert len(set_controls_actions) == 1
        assert set_controls_actions[0].controls == ["filter_b"]

    def test_filter_action_properties(self, managers_column_only_exists_in_some):
        filter = Filter(
            id="filter_id",
            column="column_categorical",
            selector=vm.RadioItems(
                id="selector_id",
                title="Test Title",
                description=vm.Tooltip(id="selector_tooltip_id", text="Test", icon="info"),
            ),
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        radio_items_properties = dbc.RadioItems().available_properties
        filter_selector_properties = set(radio_items_properties) - set(html.Div().available_properties)

        assert filter._action_triggers == {"__default__": "selector_id.value"}
        assert filter._action_outputs == {
            "__default__": "selector_id.value",
            "selector": "filter_id.children",
            "title": "selector_id_title.children",
            "description": "selector_tooltip_id-text.children",
            **{prop: f"selector_id.{prop}" for prop in filter_selector_properties},
        }
        assert filter._action_inputs == {
            "__default__": "selector_id.value",
            **{prop: f"selector_id.{prop}" for prop in filter_selector_properties},
        }


class TestFilterHierarchicalColumn:
    def test_single_filter_column(self):
        f = vm.Filter(column=["continent", "country", "city"])
        assert f._single_filter_column == "city"
        g = vm.Filter(column="species")
        assert g._single_filter_column == "species"

    def test_column_list_requires_two_names(self):
        with pytest.raises(ValueError, match="at least two"):
            vm.Filter(column=["only_one"])

    def test_column_list_requires_cascader_selector(self, managers_hierarchical_page):
        f = vm.Filter(column=["continent", "country"], targets=["hier_graph"], selector=vm.Dropdown(options=["x"]))
        model_manager["test_page"].controls = [f]
        with pytest.raises(ValueError, match="not compatible with hierarchical"):
            f.pre_build()

    def test_str_column_rejects_cascader(self):
        with pytest.raises(TypeError, match="list of column names"):
            vm.Filter(column="continent", selector=vm.Cascader(full_path=False, options={"K": ["a"]}))

    def test_dataframe_path_to_cascader_options(self):
        df = pd.DataFrame({"a": ["X", "X", "Y"], "b": ["p", "q", "p"], "c": [1, 2, 3]})
        assert _dataframe_path_to_cascader_options(df, ["a", "b", "c"]) == {
            "X": {"p": [1], "q": [2]},
            "Y": {"p": [3]},
        }

    def test_dataframe_path_to_cascader_options_empty_raises(self):
        df = pd.DataFrame({"a": [], "b": []})
        with pytest.raises(ValueError, match="empty path data"):
            _dataframe_path_to_cascader_options(df, ["a", "b"])

    def test_dataframe_path_to_cascader_options_missing_leaves(self):
        # A branch with only missing leaves has nothing to select, so it is not an option.
        df = pd.DataFrame({"region": ["EU", "EU", "AS"], "city": ["DE", None, None]})
        assert _dataframe_path_to_cascader_options(df, ["region", "city"]) == {"EU": ["DE"]}

    def test_dataframe_path_to_cascader_options_two_columns(self):
        df = pd.DataFrame({"region": ["EU", "EU", "AS"], "city": ["DE", "FR", "JP"]})
        assert _dataframe_path_to_cascader_options(df, ["region", "city"]) == {
            "AS": ["JP"],
            "EU": ["DE", "FR"],
        }

    def test_dataframe_path_to_cascader_options_four_columns(self):
        df = pd.DataFrame(
            {
                "a": ["X", "X", "X"],
                "b": ["Y", "Y", "Y"],
                "c": ["Z", "Z", "W"],
                "d": [10, 20, 5],
            }
        )
        assert _dataframe_path_to_cascader_options(df, ["a", "b", "c", "d"]) == {
            "X": {"Y": {"W": [5], "Z": [10, 20]}},
        }

    def test_dataframe_path_to_cascader_options_sorted_leaves(self):
        df = pd.DataFrame({"a": ["X", "X", "X"], "b": ["p", "p", "p"], "c": [3, 1, 2]})
        assert _dataframe_path_to_cascader_options(df, ["a", "b", "c"]) == {"X": {"p": [1, 2, 3]}}

    def test_dataframe_path_to_cascader_options_drop_duplicates(self):
        base = pd.DataFrame({"a": ["X"], "b": ["p"], "c": [1]})
        dup = pd.concat([base, base], ignore_index=True)
        expected = _dataframe_path_to_cascader_options(base, ["a", "b", "c"])
        assert _dataframe_path_to_cascader_options(dup, ["a", "b", "c"]) == expected

    def test_dataframe_path_to_cascader_options_branch_keys_stringified(self):
        df = pd.DataFrame({"code": [1, 2], "leaf": ["a", "b"]})
        assert _dataframe_path_to_cascader_options(df, ["code", "leaf"]) == {"1": ["a"], "2": ["b"]}

    @pytest.mark.parametrize(
        "tree, path, expected",
        [
            ({"Eu": ["DE"]}, ["Eu", "FR"], {"Eu": ["DE", "FR"]}),
            ({"Eu": ["DE"]}, ["As", "JP"], {"Eu": ["DE"], "As": ["JP"]}),
            ({}, ["Eu", "West", "FR"], {"Eu": {"West": ["FR"]}}),
            ({"Eu": ["DE", "FR"]}, ["Eu", "FR"], {"Eu": ["DE", "FR"]}),
            ({"Eu": ["DE"]}, ["Eu", "West", "FR"], {"Eu": ["DE"]}),
            # A path with no branch above the leaf can't be placed, so it is a no-op.
            ({"Eu": ["DE"]}, ["JP"], {"Eu": ["DE"]}),
            # A new leaf is added as a sibling under an already-existing intermediate branch dict.
            ({"Eu": {"West": ["FR"]}}, ["Eu", "North", "NO"], {"Eu": {"West": ["FR"], "North": ["NO"]}}),
        ],
        ids=[
            "existing_branch",
            "creates_missing_branch",
            "creates_nested_branches",
            "idempotent_when_leaf_already_present",
            "skips_when_path_hits_leaf_list",
            "noop_when_no_branch",
            "adds_sibling_under_existing_branch",
        ],
    )
    def test_ensure_path_in_tree(self, tree, path, expected):
        _ensure_path_in_tree(tree, path)
        assert tree == expected

    @pytest.mark.parametrize(
        "value, multi, expected",
        [
            # An empty/None selection matches no rows (a hierarchical filter with nothing selected has no path).
            (None, False, [False, False, False, False]),
            ([], True, [False, False, False, False]),
            # A single path-mode entry isolates one branch's leaf even when the leaf label is duplicated elsewhere.
            (["North", "Portland"], False, [True, False, False, False]),
            (["South", "Portland"], False, [False, False, True, False]),
            # A list of path-mode entries ORs the matches together.
            ([["North", "Portland"], ["South", "Austin"]], True, [True, False, False, True]),
            # Leaf-mode entries (a bare leaf value, as a full_path=False filter emits) carry no branch context,
            # so they match the leaf column alone. A unique leaf resolves to its one row; a duplicated leaf
            # matches every branch (the ambiguity path mode was introduced to remove).
            ("Salem", False, [False, True, False, False]),
            ("Portland", False, [True, False, True, False]),
            (["Salem", "Austin"], True, [False, True, False, True]),
            # Empty/None entries within a multi selection are skipped; the remaining path-mode entry still matches.
            ([[], ["South", "Austin"]], True, [False, False, False, True]),
        ],
        ids=[
            "none",
            "empty",
            "path_mode_single_north",
            "path_mode_single_south_duplicate_leaf",
            "path_mode_multi",
            "leaf_mode_single_unique_leaf",
            "leaf_mode_single_duplicate_leaf",
            "leaf_mode_multi_leaves",
            "path_mode_multi_skips_empty_entry",
        ],
    )
    def test_filter_hierarchical_isin(self, value, multi, expected):
        # "Portland" appears under both North and South, so only the full path disambiguates the two.
        df = pd.DataFrame(
            {
                "region": ["North", "North", "South", "South"],
                "city": ["Portland", "Salem", "Portland", "Austin"],
            }
        )
        result = _filter_hierarchical_isin(df[["region", "city"]], value, multi=multi)
        assert result.tolist() == expected

    def test_hierarchical_pre_build_populates_options_and_action_path_mode(self, managers_hierarchical_page):
        f = vm.Filter(
            column=["continent", "country"],
            targets=["hier_graph"],
            selector=vm.Cascader(multi=True, full_path=True),
        )
        model_manager["test_page"].controls = [f]
        f.pre_build()
        assert isinstance(f.selector, vm.Cascader)
        assert f.selector.options == {"As": ["JP"], "Eu": ["DE", "FR"]}
        assert f.selector.value == [["As", "JP"]]
        assert not f._dynamic
        assert not getattr(f.selector, "_dynamic", False)
        [default_action] = f.selector.actions
        assert isinstance(default_action, update_targets)
        assert default_action.targets == ["hier_graph"]
        # Path mode: the model carries every path column (in order) and the path-aware filter function.
        assert f._filter_column == ["continent", "country"]
        assert isinstance(f._filter_function, functools.partial)
        assert f._filter_function.func == _filter_hierarchical_isin
        assert f._filter_function.keywords == {"multi": True}

    def test_hierarchical_pre_build_populates_options_and_action_leaf_mode(self, managers_hierarchical_page):
        # Leaf mode (default): the hierarchical filter behaves like a flat categorical filter on the last column.
        f = vm.Filter(
            column=["continent", "country"],
            targets=["hier_graph"],
            selector=vm.Cascader(full_path=False, multi=True),
        )
        model_manager["test_page"].controls = [f]
        f.pre_build()
        assert isinstance(f.selector, vm.Cascader)
        assert f.selector.full_path is False
        assert f.selector.options == {"As": ["JP"], "Eu": ["DE", "FR"]}
        # Default value is the first branch's leaves (multi=True): the "As" branch.
        assert f.selector.value == ["JP"]
        [default_action] = f.selector.actions
        assert isinstance(default_action, update_targets)
        assert default_action.targets == ["hier_graph"]
        # Leaf mode filters by bare leaf value on the last (leaf) column.
        assert f._filter_column == "country"
        assert f._filter_function is _filter_isin

    def test_hierarchical_pre_build_path_mode_depth_mismatch_raises(self, managers_hierarchical_page):
        # Path mode: every options path must be exactly as deep as `column` is long. Here `column` has two
        # levels but the explicit options are three deep, so no path lines up with the columns.
        f = vm.Filter(
            column=["continent", "country"],
            targets=["hier_graph"],
            selector=vm.Cascader(
                multi=True, full_path=True, options={"Eu": {"West": ["FR"]}}, value=[["Eu", "West", "FR"]]
            ),
        )
        model_manager["test_page"].controls = [f]
        with pytest.raises(ValueError, match="must have exactly 2 levels"):
            f.pre_build()

    def test_hierarchical_pre_build_leaf_mode_allows_ragged_depth(self, managers_hierarchical_page):
        # Leaf mode has no depth restriction: an options tree deeper than `column` is accepted (it matches on
        # the last column regardless of tree depth).
        f = vm.Filter(
            column=["continent", "country"],
            targets=["hier_graph"],
            selector=vm.Cascader(full_path=False, multi=True, options={"Eu": {"West": ["FR"]}}, value=["FR"]),
        )
        model_manager["test_page"].controls = [f]
        f.pre_build()  # does not raise
        assert f.selector.options == {"Eu": {"West": ["FR"]}}

    def test_hierarchical_dynamic_data_without_explicit_options(
        self, managers_one_page_two_graphs_with_dynamic_data, gapminder_dynamic_first_n_last_n_function
    ):
        # Filter with dynamic data + no explicit Cascader options should be marked dynamic and pre-build should
        # populate options from the default-args data load.
        data_manager["gapminder_dynamic_first_n_last_n"] = gapminder_dynamic_first_n_last_n_function
        f = vm.Filter(
            column=["continent", "country"],
            targets=["scatter_chart"],
            selector=vm.Cascader(full_path=False, multi=False),
        )
        model_manager["test_page"].controls = [f]
        f.pre_build()
        assert f._dynamic
        assert f.selector._dynamic
        assert isinstance(f.selector, vm.Cascader)
        # Options come from the default-args gapminder load: keyed by continent, leaves are countries.
        assert set(f.selector.options.keys()) == {"Africa", "Americas", "Asia", "Europe", "Oceania"}

    def test_hierarchical_dynamic_data_with_explicit_options(
        self, managers_one_page_two_graphs_with_dynamic_data, gapminder_dynamic_first_n_last_n_function
    ):
        data_manager["gapminder_dynamic_first_n_last_n"] = gapminder_dynamic_first_n_last_n_function
        f = vm.Filter(
            column=["continent", "country"],
            targets=["scatter_chart"],
            selector=vm.Cascader(full_path=False, multi=False, options={"Oceania": ["NZ"], "Europe": ["DE"]}),
        )
        model_manager["test_page"].controls = [f]
        f.pre_build()
        assert not f._dynamic
        assert not getattr(f.selector, "_dynamic", False)
        assert isinstance(f.selector, vm.Cascader)
        assert f.selector.options == {"Oceania": ["NZ"], "Europe": ["DE"]}

    def test_hierarchical_missing_path_column_raises(self, managers_column_only_exists_in_some):
        f = vm.Filter(
            column=["continent", "country"],
            targets=["column_categorical_exists_1"],
            selector=vm.Cascader(full_path=False, multi=False),
        )
        model_manager["test_page"].controls = [f]
        with pytest.raises(ValueError, match="continent"):
            f.pre_build()

    def test_hierarchical_pre_build_coerces_datetime_leaf_column(self, managers_hierarchical_page):
        f = vm.Filter(column=["continent", "joined_at"], targets=["hier_graph"])
        model_manager["test_page"].controls = [f]
        f.pre_build()
        assert f.selector.options == {
            "As": [date(2024, 3, 30)],
            "Eu": [date(2024, 1, 31), date(2024, 2, 29)],
        }
        # Default selector is path mode (full_path=True): default value is the first branch's full path(s) (multi=True).
        assert f.selector.value == [["As", date(2024, 3, 30)]]

    def test_hierarchical_call_recomputes_options(self, managers_hierarchical_page):
        # Filter.__call__ (runtime) rebuilds the Cascader with a freshly-computed options tree from the
        # incoming target_to_data_frame — proving dynamic parameters propagate through to the selector.
        f = vm.Filter(
            column=["continent", "country"],
            targets=["hier_graph"],
            selector=vm.Cascader(full_path=False, id="test_selector_id", multi=True),
        )
        model_manager["test_page"].controls = [f]
        f.pre_build()

        new_df = pd.DataFrame({"continent": ["Eu", "As"], "country": ["DE", "JP"], "gdp": [1.0, 2.0]})
        selector_build = f(target_to_data_frame={"hier_graph": new_df}, current_value=None)["test_selector_id"]
        assert selector_build.options == {"As": ["JP"], "Eu": ["DE"]}

    def test_hierarchical_call_preserves_stale_current_value(self, managers_hierarchical_page):
        # Path mode: if the user's selected path disappears from the new dataframe, it is restored directly into
        # the options tree (it carries its own branch context) — matching the categorical dynamic-filter contract
        # where selections survive data reloads (filter may then match zero rows, but the value stays valid).
        f = vm.Filter(
            column=["continent", "country"],
            targets=["hier_graph"],
            selector=vm.Cascader(
                id="test_selector_id", multi=True, full_path=True, options={"Eu": ["DE", "FR"], "As": ["JP"]}
            ),
        )
        model_manager["test_page"].controls = [f]
        f.pre_build()

        # New data drops "FR" from the tree, but user still has the "Eu > FR" path selected.
        new_df = pd.DataFrame({"continent": ["Eu", "As"], "country": ["DE", "JP"], "gdp": [1.0, 2.0]})
        selector_build = f(target_to_data_frame={"hier_graph": new_df}, current_value=[["Eu", "FR"]])[
            "test_selector_id"
        ]
        assert selector_build.options == {"As": ["JP"], "Eu": ["DE", "FR"]}

    def test_hierarchical_call_ignores_current_value_still_present_in_tree(self, managers_hierarchical_page):
        f = vm.Filter(
            column=["continent", "country"],
            targets=["hier_graph"],
            selector=vm.Cascader(
                id="test_selector_id", multi=True, full_path=True, options={"Eu": ["DE", "FR"], "As": ["JP"]}
            ),
        )
        model_manager["test_page"].controls = [f]
        f.pre_build()

        new_df = pd.DataFrame({"continent": ["Eu", "As"], "country": ["DE", "JP"], "gdp": [1.0, 2.0]})
        selector_build = f(target_to_data_frame={"hier_graph": new_df}, current_value=[["Eu", "DE"]])[
            "test_selector_id"
        ]
        assert selector_build.options == {"As": ["JP"], "Eu": ["DE"]}

    def test_hierarchical_call_leaf_mode_restores_stale_leaf_at_previous_path(self, managers_hierarchical_page):
        # Leaf mode: a stale leaf current_value carries no branch context, so its previous path is looked up in
        # the selector's prior options and the leaf is restored there, mirroring the categorical contract.
        f = vm.Filter(
            column=["continent", "country"],
            targets=["hier_graph"],
            selector=vm.Cascader(
                full_path=False, id="test_selector_id", multi=True, options={"Eu": ["DE", "FR"], "As": ["JP"]}
            ),
        )
        model_manager["test_page"].controls = [f]
        f.pre_build()

        # "FR" is dropped from the new data; as a bare leaf it is restored under its previous parent "Eu".
        new_df = pd.DataFrame({"continent": ["Eu", "As"], "country": ["DE", "JP"], "gdp": [1.0, 2.0]})
        selector_build = f(target_to_data_frame={"hier_graph": new_df}, current_value=["FR"])["test_selector_id"]
        assert selector_build.options == {"As": ["JP"], "Eu": ["DE", "FR"]}


class TestFilterBuild:
    """Tests filter build method."""

    @pytest.mark.usefixtures("managers_column_only_exists_in_some")
    @pytest.mark.parametrize(
        "test_column, test_selector",
        [
            ("column_categorical", vm.Checklist()),
            ("column_categorical", vm.Dropdown()),
            ("column_categorical", vm.Dropdown(multi=False)),
            ("column_categorical", vm.RadioItems()),
            ("column_numerical", vm.Slider()),
            ("column_numerical", vm.Slider(range=True)),
            ("column_boolean", vm.Switch()),
            ("column_boolean", vm.Switch(value=True)),
            ("column_date", vm.DatePicker()),
            ("column_date", vm.DatePicker(range=False)),
            ("column_datetime", vm.DatePicker()),
            ("column_datetime", vm.TimePicker()),
            ("column_datetime", vm.TimePicker(range=False)),
            ("column_time", vm.TimePicker()),
            ("column_time", vm.TimePicker(range=False)),
            (["column_hierarchical_parent", "column_hierarchical_leaf"], vm.Cascader(full_path=False)),
            (["column_hierarchical_parent", "column_hierarchical_leaf"], vm.Cascader(full_path=False, multi=False)),
        ],
    )
    def test_filter_build(self, test_column, test_selector):
        filter = vm.Filter(id="filter-id", column=test_column, selector=test_selector)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        result = filter.build()
        expected = html.Div(
            id="filter-id",
            children=html.Div(
                children=[test_selector.build(), dcc.Store(id=f"{test_selector.id}_guard_actions_chain", data=False)]
            ),
            hidden=False,
        )

        assert_component_equal(result, expected)

    @pytest.mark.usefixtures("managers_one_page_two_graphs_with_dynamic_data")
    @pytest.mark.parametrize(
        "test_column, test_selector",
        [
            ("continent", vm.Checklist()),
            ("continent", vm.Dropdown()),
            ("continent", vm.Dropdown(multi=False)),
            ("continent", vm.RadioItems()),
            ("pop", vm.Slider()),
            ("pop", vm.Slider(range=True)),
            ("year", vm.DatePicker()),
            ("year", vm.DatePicker(range=False)),
            (["continent", "country"], vm.Cascader(full_path=False)),
        ],
    )
    def test_dynamic_filter_build(self, test_column, test_selector, gapminder_dynamic_first_n_last_n_function):
        # Adding dynamic data_frame to data_manager
        data_manager["gapminder_dynamic_first_n_last_n"] = gapminder_dynamic_first_n_last_n_function
        filter = vm.Filter(id="filter_id", column=test_column, selector=test_selector)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        result = filter.build()
        expected = dcc.Loading(
            id="filter_id",
            children=html.Div(
                children=[test_selector.build(), dcc.Store(id=f"{test_selector.id}_guard_actions_chain", data=False)]
            ),
            color="grey",
            overlay_style={"visibility": "visible"},
        )

        assert_component_equal(result, expected, keys_to_strip={"className"})

    @pytest.mark.usefixtures("managers_one_page_two_graphs")
    @pytest.mark.parametrize("visible", [True, False])
    def test_filter_build_visible(self, visible):
        filter = vm.Filter(id="filter-id", column="continent", visible=visible)
        model_manager["test_page"].controls = [filter]

        filter.pre_build()
        result = filter.build()
        expected = html.Div(id="filter-id", hidden=not visible)

        assert_component_equal(result, expected, keys_to_strip={"children"})

    @pytest.mark.usefixtures("managers_one_page_two_graphs_with_dynamic_data")
    @pytest.mark.parametrize("visible", [True, False])
    def test_dynamic_filter_build_visible(self, gapminder_dynamic_first_n_last_n_function, visible):
        data_manager["gapminder_dynamic_first_n_last_n"] = gapminder_dynamic_first_n_last_n_function
        filter = vm.Filter(id="filter_id", column="continent", visible=visible)
        model_manager["test_page"].controls = [filter]
        filter.pre_build()

        result = filter.build()
        expected = dcc.Loading(
            id="filter_id",
            color="grey",
            overlay_style={"visibility": "visible"},
            className="d-none" if not visible else "",
        )

        assert_component_equal(result, expected, keys_to_strip={"children"})

    @pytest.mark.parametrize("range_mode", [True, False])
    def test_dynamic_datetime_filter_build(self, range_mode, managers_datetime_dynamic_data):
        """A dynamic DateTimePicker filter wraps in dcc.Loading and hides only the visible inputs on reload."""
        filter = vm.Filter(
            id="filter_id", column="column_datetime", selector=vm.DateTimePicker(id="dtp", range=range_mode)
        )
        model_manager["test_page"].controls = [filter]
        filter.pre_build()
        assert filter._dynamic

        result = filter.build()
        assert isinstance(result, dcc.Loading)

        # The reload-hide targets the inputs wrapper (not the non-visual proxy dcc.Store at selector.id): the
        # layout class is preserved (append, not overwrite) and the title, which sits outside the wrapper, stays
        # visible during reload.
        layout_class = "vizro_datetime_picker_range" if range_mode else "vizro_datetime_picker_single"
        wrapper = result["dtp_datetime_wrapper"]
        assert wrapper.className == f"{layout_class} invisible"

        # The proxy dcc.Store keeps selector.id and has no className applied to it (it renders nothing).
        assert not getattr(result["dtp"], "className", None)
        # The guard store starts False, matching every other dynamic selector.
        assert result["dtp_guard_actions_chain"].data is False
