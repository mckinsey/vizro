from __future__ import annotations

import functools
import re
from collections.abc import Callable, Iterable
from contextlib import suppress
from datetime import datetime as dt_datetime
from datetime import time as dt_time
from typing import Any, Literal, cast

import pandas as pd
from dash import dcc, html
from pandas.api.types import is_bool_dtype, is_datetime64_any_dtype, is_numeric_dtype
from pydantic import Field, PrivateAttr, model_validator

from vizro._constants import FILTER_ACTION_PREFIX
from vizro.managers import data_manager, model_manager
from vizro.managers._data_manager import DataSourceName, _DynamicData
from vizro.managers._model_manager import FIGURE_MODELS
from vizro.models import VizroBaseModel
from vizro.models._components.form import (
    DatePicker,
    Dropdown,
    Slider,
    Switch,
    TimePicker,
)
from vizro.models._components.form.cascader import (
    Cascader,
    _iter_cascader_paths_depth_first,
    _normalize_cascader_path,
)
from vizro.models._controls._controls_utils import (
    SELECTORS,
    _is_categorical_selector,
    _is_hierarchical_selector,
    _is_numerical_date_or_datetime_selector,
    _is_range_selector,
    build_default_control_selector_actions,
    check_control_targets,
    extract_control_targets,
    get_control_parent,
    get_selector_default_value,
    warn_ignored_control_sync_targets,
    warn_missing_id_for_url_control,
)
from vizro.models._models_utils import _log_call
from vizro.models.types import FigureType, ModelID, MultiValueType, SelectorType, SingleValueType, _IdProperty

DEFAULT_SELECTORS: dict[str, Callable[..., SelectorType]] = {
    # A numerical column defaults to a range slider, expressed as Slider(range=True).
    "numerical": functools.partial(Slider, range=True),
    "categorical": Dropdown,
    "date": DatePicker,
    "datetime": DatePicker,
    "time": TimePicker,
    "boolean": Switch,
    # A hierarchical column defaults to a path-mode Cascader (full_path=True, the Cascader default): auto-generated
    # options can repeat leaf labels across branches, and path mode addresses each selection by its full
    # root-to-leaf path unambiguously.
    "hierarchical": Cascader,
}

# This disallowed selectors for each column type map is based on the discussion at the following link:
# See https://github.com/mckinsey/vizro/pull/319#discussion_r1524888171
# Really numerical data should also disallow SELECTORS["boolean"], but we enable it so that a column
# of 0s and 1s can be interpreted as boolean data. We could modify the detection of data type in
# validate_column_type to check for this case, but this would mean checking actual data values. This is
# something we should avoid at least until we have moved to narwhals since maybe it's an unnecessary
# performance hit.
DISALLOWED_SELECTORS = {
    "numerical": SELECTORS["date"] + SELECTORS["datetime"] + SELECTORS["time"],
    "date": SELECTORS["numerical"] + SELECTORS["boolean"] + SELECTORS["datetime"] + SELECTORS["time"],
    # DatePicker, DateTimePicker, and TimePicker are all allowed on "datetime" columns
    "datetime": SELECTORS["numerical"] + SELECTORS["boolean"],
    "time": SELECTORS["numerical"] + SELECTORS["boolean"] + SELECTORS["date"] + SELECTORS["datetime"],
    "categorical": SELECTORS["numerical"]
    + SELECTORS["date"]
    + SELECTORS["datetime"]
    + SELECTORS["time"]
    + SELECTORS["boolean"],
    "boolean": SELECTORS["numerical"] + SELECTORS["date"] + SELECTORS["datetime"] + SELECTORS["time"],
    "hierarchical": SELECTORS["numerical"]
    + SELECTORS["categorical"]
    + SELECTORS["date"]
    + SELECTORS["datetime"]
    + SELECTORS["time"]
    + SELECTORS["boolean"],
}

# Accepts "HH:MM" and "HH:MM:SS" formats. These are the only that the underlying dmc.TimePicker selector can produce.
_TIME_REGEX = re.compile(r"^\d{2}:\d{2}(:\d{2})?$")
# Accepts "YYYY-MM-DD<sep>HH:MM" and "YYYY-MM-DD<sep>HH:MM:SS" formats produced by dmc.DateTimePicker.
# Mantine accepts "T" as a separator on input but emits values with a space separator after user
# interaction — the regex (and the precision detection below) must tolerate both.
_DATETIME_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?$")
# Pure ISO date — emitted by DateTimePicker when the time portion is cleared.
_DATE_ONLY_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME_PARTS_HH_MM = 2  # "HH:MM".split(":") → 2 parts, that is, no seconds in format
_RANGE_VALUE_LEN = 2  # Range filters always carry exactly [start, end].

# Column types whose filter options/bounds can update when the underlying data source is dynamic.
# "time" and "boolean" are always static.
# The TimePicker on a "datetime" column is also always static (no min/max concept to derive dynamically).
_DYNAMIC_COLUMN_TYPES = {"numerical", "categorical", "date", "datetime", "hierarchical"}


def _to_dt_time(entry: Any) -> Any:
    """Convert a single series entry to a `datetime.time`, leaving nulls untouched.

    A time-of-day column is not necessarily datetime64: it is just as likely to hold `datetime.time`
    objects or "HH:MM[:SS]" strings, and it may contain nulls.

    Only values that genuinely carry a time of day are converted: `datetime.time`, `datetime.datetime`
    (including `pd.Timestamp`) and "HH:MM[:SS]" strings. Anything else, a date-only value included,
    becomes null so that it simply doesn't match, rather than raising when it's compared later on.
    A date carries no time of day, so reading it as midnight would silently match early-morning
    filters instead.
    """
    if pd.isna(entry):
        return entry
    if isinstance(entry, dt_time):
        return entry
    # Checked before dt_date because dt_datetime subclasses it, and only the former has a time of day.
    if isinstance(entry, dt_datetime):
        return entry.time()
    if isinstance(entry, str) and _TIME_REGEX.match(entry):
        with suppress(ValueError, TypeError):
            return pd.Timestamp(entry).time()
    return None


def _to_timestamp(entry: Any) -> Any:
    """Convert a single series entry to a `pd.Timestamp`, or to `NaT` if it carries no date and time.

    The datetime counterpart of `_to_dt_time`: a datetime column may hold `datetime.datetime` objects or
    "YYYY-MM-DD[T ]HH:MM[:SS]" strings rather than datetime64. Nulls and anything else become `NaT`, which matches
    nothing.
    """
    if pd.isna(entry):
        return pd.NaT
    if isinstance(entry, dt_datetime):
        return pd.Timestamp(entry)
    if isinstance(entry, str) and _DATETIME_REGEX.match(entry):
        with suppress(ValueError, TypeError):
            return pd.Timestamp(entry)
    return pd.NaT


def _coerce_temporal(  # noqa: PLR0912
    series: pd.Series, value: list[Any], normalize_precision: bool = False
) -> tuple[pd.Series, list[Any]]:
    """If needed, coerce `series` and `value` to comparable temporal objects.

    Handles three input shapes:
      - "HH:MM[:SS]" time-of-day strings (from TimePicker) -> compare as `datetime.time`.
      - "YYYY-MM-DDTHH:MM[:SS]" ISO datetime strings (from DateTimePicker) -> compare as `pd.Timestamp`.
      - Date strings on a datetime64 series (from DatePicker) -> compare as `datetime.date`.

    `normalize_precision=True` strips microseconds (and optionally seconds) from the series to make
    comparisons consistent with the user-provided string format.
    """
    # Mixed-precision range filter (DateTimePicker with one end's time cleared): if at least one
    # value is a full datetime and at least one is date-only, pad the date-only entries to full
    # datetimes position-wise so they can be compared on equal footing — index 0 is start-of-day,
    # index 1 is end-of-day. (Both-date-only and both-full-datetime cases fall through to the
    # existing _is_date / _is_datetime branches unchanged.)
    if len(value) == _RANGE_VALUE_LEN:
        has_full_datetime = any(_DATETIME_REGEX.match(str(v)) for v in value)
        has_date_only = any(_DATE_ONLY_REGEX.match(str(v)) for v in value)
        if has_full_datetime and has_date_only:
            value = [
                f"{v}T00:00:00"
                if (i == 0 and isinstance(v, str) and _DATE_ONLY_REGEX.match(v))
                else f"{v}T23:59:59"
                if (i == 1 and isinstance(v, str) and _DATE_ONLY_REGEX.match(v))
                else v
                for i, v in enumerate(value)
            ]

    _is_time = value and all(_TIME_REGEX.match(str(v)) for v in value)
    # IMPORTANT: check _is_datetime before _is_date so that an ISO datetime string is not collapsed to a date.
    _is_datetime = not _is_time and value and all(_DATETIME_REGEX.match(str(v)) for v in value)
    # On a column of `datetime.date` objects the selected values arrive as date strings, as Dash serializes options.
    _is_date = (
        not _is_time
        and not _is_datetime
        and (is_datetime64_any_dtype(series) or pd.api.types.infer_dtype(series, skipna=True) == "date")
    )

    if _is_time:
        if is_datetime64_any_dtype(series):
            # Converting Timestamp to datetime.time
            series = series.dt.time
        else:
            # The column isn't guaranteed to be datetime64, so coerce entry by entry to make sure we end up
            # comparing datetime.time against datetime.time rather than against strings or nulls.
            series = series.map(_to_dt_time)

        if normalize_precision:
            # If no `value` has seconds defined, strip seconds from the input series as well to ensure comparability.
            strip_seconds = all(len(str(v).split(":")) == _TIME_PARTS_HH_MM for v in value)
            # Nulls have no precision to strip and must stay null so that they don't match anything.
            # Both levels of precision are stripped in a single pass to keep this to one traversal.
            series = series.map(
                lambda v: (
                    v.replace(microsecond=0, second=0)
                    if isinstance(v, dt_time) and strip_seconds
                    else v.replace(microsecond=0)
                    if isinstance(v, dt_time)
                    else v
                )
            )

        # Time selector: convert "HH:MM" or "HH:MM:SS" input value strings to datetime.time objects.
        value = pd.to_datetime(value, format="mixed").time

    elif _is_datetime:
        # DateTimePicker selector: convert ISO datetime strings to Timestamps and compare against the datetime series.
        # Use format="ISO8601" so a mix of "YYYY-MM-DDTHH:MM" and "YYYY-MM-DDTHH:MM:SS" parses correctly.
        value_strs = [str(v) for v in value]
        value = list(pd.to_datetime(value_strs, format="ISO8601"))

        if not is_datetime64_any_dtype(series):
            # Coerce entry by entry so that Timestamps are compared against Timestamps rather than strings.
            # Entries in different time zones cannot share one dtype, so such a column matches nothing.
            try:
                series = pd.to_datetime(series.map(_to_timestamp))
            except ValueError:
                series = pd.Series(pd.NaT, index=series.index, name=series.name)

        # If the series is tz-aware, localize the (naive) parsed values to its tz so comparisons don't raise.
        # Convention: the typed wall-clock time represents a moment in the series's own timezone.
        # nonexistent/ambiguous guard against DST-transition wall-clock times (e.g. the spring-forward gap
        # or the fall-back overlap), which would otherwise raise instead of filtering.
        if is_datetime64_any_dtype(series) and getattr(series.dt, "tz", None) is not None:
            value = [
                pd.Timestamp(v).tz_localize(series.dt.tz, nonexistent="shift_forward", ambiguous=True) for v in value
            ]

        if normalize_precision and is_datetime64_any_dtype(series):
            # Strip sub-second precision from the series.
            series = series.dt.floor("s")
            # If no `value` has seconds defined, also strip seconds from the series.
            # The separator is "T" on input or " " after Mantine round-trips the value — normalize both.
            if all(len(v.replace(" ", "T").split("T")[1].split(":")) == _TIME_PARTS_HH_MM for v in value_strs):
                series = series.dt.floor("min")

    elif _is_date:
        # Date selector: convert date strings to datetime.date objects.
        value = pd.to_datetime(value).date
        if is_datetime64_any_dtype(series):
            # Converting Timestamp to datetime.date
            series = series.dt.date

    return series, value


def _filter_isin(series: pd.Series, value: MultiValueType) -> pd.Series:
    """Filter using .isin() - works with boolean/categorical data.

    Switch selectors work with 0/1 columns due to pandas automatic type conversion:
    >>> pd.Series([0, 1]).isin([False])  # [True, False]
    >>> pd.Series([False, True]).isin([1])  # [False, True]
    """
    # A single-select selector supplies a scalar; wrap it so `.isin` always receives a list of selected values.
    value = value if isinstance(value, list) else [value]

    # Skip filtering if any value is missing — both pickers must be set for a range filter.
    if any(v in [None, ""] for v in value):
        return pd.Series(True, index=series.index)

    # If needed, coerce series and value to comparable time or date objects based on value format.
    series, value = _coerce_temporal(series=series, value=value, normalize_precision=True)
    return series.isin(value)


def _filter_between(series: pd.Series, value: list[float] | list[str | None]) -> pd.Series:
    """Filter using .between() - works with numerical/date/time range data.

    Time-of-day ranges that cross midnight are handled with an OR condition:
    >>> _filter_between(pd.Series([dt_time(23, 0)]), [dt_time(21, 0), dt_time(6, 0)])  # [True]
    >>> _filter_between(pd.Series([dt_time(12, 0)]), [dt_time(21, 0), dt_time(6, 0)])  # [False]
    """
    # Skip filtering if any value is missing — both pickers must be set for a range filter.
    if any(v in [None, ""] for v in value):
        return pd.Series(True, index=series.index)

    # If needed, coerce series and value to comparable time or date objects based on value format.
    series, value = _coerce_temporal(series=series, value=value, normalize_precision=False)

    # Handle time-of-day ranges that cross midnight: for example, [21:00, 06:00] means time >= 21:00 OR time <= 06:00.
    if isinstance(value[0], dt_time) and value[0] > value[1]:
        return (series >= value[0]) | (series <= value[1])
    return series.between(value[0], value[1], inclusive="both")


def _filter_hierarchical_isin(df: pd.DataFrame, value: Any, *, multi: bool) -> pd.Series:
    """Filter rows of a path-mode hierarchical filter against the selected entries.

    Backs path-mode hierarchical filters (`Cascader.full_path=True`). `df` holds the filter's path columns in
    root-to-leaf order (branch columns first, the leaf column last). Each selected entry is one of two shapes:

    * A path-mode entry: a full root-to-leaf path (a list of node values from root to leaf). It is matched
      across all its columns, so duplicate leaf labels in different branches filter independently.
    * A leaf-mode entry: a bare leaf value with no branch context. It is matched against the leaf column alone,
      exactly as a leaf-mode filter (`full_path=False`) matches. This is the pre-path-mode shape; it can still
      reach a path-mode filter (for example a value persisted or set while the filter was in leaf mode), so both
      shapes are accepted here. A leaf-mode entry cannot disambiguate a leaf label duplicated across branches.

    `multi` disambiguates the value shape (the Cascader emits one entry when `multi=False`, a list of entries
    when `multi=True`): a flat list of scalars is a single path-mode entry under `multi=False`, but a list of
    separate leaf-mode entries under `multi=True`.

    Branch labels are compared as strings, because `_dataframe_path_to_cascader_options` builds the option tree
    with stringified branch keys. The leaf reuses `_filter_isin` so that temporal/boolean leaves which arrive
    as strings still coerce and match the underlying column.

    An empty/None selection matches no rows (returns an empty result), because a hierarchical filter with
    nothing selected has no path to match against.
    """
    if not value:
        return pd.Series(False, index=df.index)
    # multi=False: `value` is a single entry (one path-mode or one leaf-mode entry).
    # multi=True: `value` is a list of entries (path-mode and/or leaf-mode).
    entries = (value if isinstance(value, (list, tuple)) else [value]) if multi else [value]
    leaf_column = df.columns[-1]
    mask = pd.Series(False, index=df.index)
    for entry in entries:
        if entry is None or (isinstance(entry, (list, tuple)) and not len(entry)):
            continue
        if not isinstance(entry, (list, tuple)):
            # Leaf-mode entry: a bare leaf value with no branch context, so match the leaf column alone.
            mask |= _filter_isin(df[leaf_column], [entry])
            continue
        # Path-mode entry: match each segment against its column, root to leaf; all must match (AND).
        row_matches = pd.Series(True, index=df.index)
        for position, (column, segment) in enumerate(zip(df.columns, entry)):
            is_leaf = position == len(entry) - 1
            row_matches &= _filter_isin(df[column], [segment]) if is_leaf else df[column].astype(str) == str(segment)
        mask |= row_matches
    return mask


def _paths_in_tree(tree: dict[str, Any]) -> set[tuple[Any, ...]]:
    """Set of all full root-to-leaf paths present in `tree` (branch labels as `str`, leaf kept typed)."""
    return {_normalize_cascader_path(path) for path in _iter_cascader_paths_depth_first(tree)}


def _ensure_path_in_tree(tree: dict[str, Any], path: list[Any]) -> None:
    """Insert a full root-to-leaf `path` into `tree`, creating any missing branch dicts on the way.

    `path` is `[*branch_labels, leaf]`. Branch labels are stringified to match the option tree built by
    `_dataframe_path_to_cascader_options`; the leaf keeps its scalar type. Used to re-insert a currently
    selected path that a data reload dropped, so the selection stays valid even if it now matches no rows.
    Because the path carries its own branch context, no lookup of previous options is needed.

    Example:
        >>> tree = {"Eu": ["DE"]}
        >>> _ensure_path_in_tree(tree, ["Eu", "FR"])
        >>> tree
        {'Eu': ['DE', 'FR']}
        >>> _ensure_path_in_tree(tree, ["As", "East", "JP"])
        >>> tree
        {'Eu': ['DE', 'FR'], 'As': {'East': ['JP']}}
    """
    *branch, leaf = path
    if not branch:
        return  # a valid path has at least one branch label above the leaf
    node = tree
    for key in map(str, branch[:-1]):
        child = node.get(key)
        if child is None:
            child = {}
            node[key] = child
        elif not isinstance(child, dict):
            return  # shape mismatch — a leaf list already lives where we'd need a branch dict
        node = child
    terminal = str(branch[-1])
    existing = node.get(terminal)
    if existing is None:
        node[terminal] = [leaf]
    elif isinstance(existing, list) and leaf not in existing:
        existing.append(leaf)


def _dataframe_path_to_cascader_options(df: pd.DataFrame, path_columns: list[str]) -> dict[str, Any]:
    """Build nested Cascader options from unique rows via groupby then nested dict (str keys, list leaves).

    Callers must pass at least two column names (hierarchical filter path + leaf); see `Filter.column`.
    """
    # A row without a leaf cannot be selected. Drop it here so that a branch is never left with an empty leaf list.
    sub = df[path_columns].dropna(subset=path_columns[-1]).drop_duplicates()
    if sub.empty:
        raise ValueError("Cannot build cascader options from empty path data.")

    branch_cols = path_columns[:-1]
    leaf_col = path_columns[-1]

    def _sorted_unique_leaves(s: pd.Series) -> list[Any]:
        return sorted(s.unique().tolist())

    leaves_by_branch = sub.groupby(branch_cols, observed=True, sort=True)[leaf_col].apply(_sorted_unique_leaves)

    def _assign_nested(root: dict[str, Any], branch_key: Any, leaves: list[Any]) -> None:
        parts = branch_key if isinstance(branch_key, tuple) else (branch_key,)
        node = root
        for k in parts[:-1]:
            node = node.setdefault(str(k), {})
        node[str(parts[-1])] = leaves

    out: dict[str, Any] = {}
    for branch_key, leaves in leaves_by_branch.items():
        _assign_nested(out, branch_key, leaves)
    return out


class Filter(VizroBaseModel):
    """Filter the data supplied to `targets`.

    Abstract: Usage documentation
        [How to use filters](../user-guides/filters.md)

    Example:
        ```python
        import vizro.models as vm

        vm.Filter(column="species")
        vm.Filter(column=["continent", "country"])
        ```
    """

    type: Literal["filter"] = "filter"
    column: str | list[str] = Field(
        description="Name of the column to filter, or an ordered list of column names for a hierarchical filter."
    )
    targets: list[ModelID] = Field(
        default=[],
        description="Target component to be affected by filter. "
        "If none are given then target all components on the page that use `column`.",
    )
    selector: SelectorType | None = None
    show_in_url: bool = Field(
        default=False,
        description=(
            "Whether the filter should be included in the URL query string. "
            "Useful for bookmarking or sharing dashboards with specific filter values pre-set."
        ),
    )
    visible: bool = Field(
        default=True,
        description="Whether the filter should be visible.",
    )

    _dynamic: bool = PrivateAttr(False)
    # Accepts a Series for flat/leaf-mode filters and a DataFrame for path-mode hierarchical filters (column is a list).
    _filter_function: Callable[[pd.Series | pd.DataFrame, Any], pd.Series] = PrivateAttr()
    # The column(s) the filter function operates on: the leaf column for flat/leaf-mode filters, or the full
    # ordered path for path-mode hierarchical filters. Kept separate from the public `column` field (which
    # retains the user-provided config) so runtime code and validators still see the original value.
    _filter_column: str | list[str] = PrivateAttr()
    _selector_properties: set[str] = PrivateAttr(set())
    _column_type: Literal["hierarchical", "numerical", "categorical", "date", "datetime", "time", "boolean"] = (
        PrivateAttr()
    )
    # Direct control-sync targets (other Filter/Parameter ids this control keeps in sync), stashed here when the
    # default sync chain is built so the post-pre_build finalization (see `finalize_control_sync_chains`) can compute
    # the transitive mesh even though `extract_control_targets` removes them from `targets` in place.
    _synced_control_targets: list[ModelID] = PrivateAttr(default_factory=list)
    # True only when the selector runs the framework-generated default action chain (i.e. `actions` was not set
    # explicitly). Finalization may subsume such a control into another control's collapsed sync (guard its chain and
    # fold its figures into the union). A control with explicit `actions` (custom or `[]`) has this False and is kept
    # as a plain sync target - its value is set but its own chain is left to run (or not) as configured.
    _has_default_selector_actions: bool = PrivateAttr(default=False)

    @model_validator(mode="after")
    def check_id_set_for_url_control(self):
        """Check that the filter has an `id` set if it is shown in the URL."""
        # If the filter is shown in the URL, it should have an `id` set to ensure stable and readable URLs.
        warn_missing_id_for_url_control(control=self)
        return self

    @model_validator(mode="after")
    def _validate_column_and_selector_pairing(self):
        if isinstance(self.column, list) and len(self.column) <= 1:
            raise ValueError("When column is a list, provide at least two column names.")
        elif isinstance(self.column, str) and self.selector is not None and _is_hierarchical_selector(self.selector):
            raise TypeError("For a hierarchical selector, `column` must be a list of column names.")
        return self

    @property
    def _single_filter_column(self) -> str:
        return self.column if isinstance(self.column, str) else self.column[-1]

    @property
    def _action_outputs(self) -> dict[str, _IdProperty]:
        # Note this relies on the fact that filters are pre-built upfront in Vizro._pre_build. Otherwise,
        # control.selector might not be set. Cast is justified as the selector is set in pre_build and is not None.
        selector = cast(SelectorType, self.selector)
        return {
            "selector": f"{self.id}.children",
            **selector._action_outputs,
            **(
                {selector_prop: f"{selector.id}.{selector_prop}" for selector_prop in self._selector_properties}
                if self._selector_properties
                else {}
            ),
        }

    @property
    def _action_triggers(self) -> dict[str, _IdProperty]:
        # Note this relies on the fact that filters are pre-built upfront in Vizro._pre_build. Otherwise,
        # control.selector might not be set. Cast is justified as the selector is set in pre_build and is not None.
        selector = cast(SelectorType, self.selector)
        return selector._action_triggers

    @property
    def _action_inputs(self) -> dict[str, _IdProperty]:
        # Note this relies on the fact that filters are pre-built upfront in Vizro._pre_build. Otherwise,
        # control.selector might not be set. Cast is justified as the selector is set in pre_build and is not None.
        selector = cast(SelectorType, self.selector)
        return {
            **selector._action_inputs,
            **(
                {selector_prop: f"{selector.id}.{selector_prop}" for selector_prop in self._selector_properties}
                if self._selector_properties
                else {}
            ),
        }

    def __call__(self, target_to_data_frame: dict[ModelID, pd.DataFrame], current_value: Any):
        # Only relevant for a dynamic filter and non-boolean selectors. Boolean selectors don't need to be dynamic,
        # as their options are always set to True/False.
        # Although targets are fixed at build time, the validation logic is repeated during runtime, so if a column
        # is missing then it will raise an error. We could change this if we wanted.
        targeted_data = self._validate_targeted_data(
            {target: data_frame for target, data_frame in target_to_data_frame.items() if target in self.targets},
            eagerly_raise_column_not_found_error=True,
        )

        # "date" and "datetime" share the same underlying datetime64 dtype; which one _validate_column_type reports
        # depends on the *values* (whether any row carries a time-of-day), so it can legitimately flip across data
        # reloads - e.g. a datetime column whose reloaded subset happens to be all-midnight now reads as "date". That
        # is not a schema change, so tolerate it (a DateTimePicker/DatePicker filter still renders and filters fine);
        # any other type change is genuine drift and must still raise.
        _temporal_types = {"date", "datetime"}
        column_type = self._validate_column_type(targeted_data)
        if column_type != self._column_type and not {column_type, self._column_type} <= _temporal_types:
            raise ValueError(
                f"{self._single_filter_column} has changed type from {self._column_type} to {column_type}. "
                "A filtered column cannot change type while the dashboard is running."
            )

        # Cast is justified as the selector is set in pre_build and is not None.
        selector = cast(SelectorType, self.selector)

        if _is_categorical_selector(selector):
            selector_call_obj = selector(options=self._get_options(targeted_data, current_value))
        elif _is_numerical_date_or_datetime_selector(selector):
            # DateTimePicker joins the numerical/date selectors here: only its date portion is dynamic, and
            # selector.__call__(min, max) rebuilds it with the refreshed date bounds (min/max are coerced to
            # dates inside). The always-static time portion is unaffected.
            _min, _max = self._get_min_max(targeted_data, current_value)
            selector_call_obj = selector(min=_min, max=_max)
        elif _is_hierarchical_selector(selector):
            selector_call_obj = selector(options=self._get_hierarchical_options(target_to_data_frame, current_value))
        else:
            # Time and boolean filters cannot yet be dynamic.
            selector_call_obj = selector.build()

        # The filter is dynamic, so a guard component (data=True) needs to be added to prevent unexpected action firing.
        selector_call_obj = html.Div(
            children=[
                selector_call_obj,
                dcc.Store(id=f"{selector.id}_guard_actions_chain", data=True),
            ]
        )

        return selector_call_obj

    @_log_call
    def pre_build(self):  # noqa: PLR0912
        # Split control targets (used to sync this filter with another control) out of self.targets; they are
        # validated and handled differently to the figure targets that remain.
        targeted_controls = extract_control_targets(control=self)

        # If it's a page filter, validate that targets are present on the page where the filter is defined.
        # If it's a container filter, validate that targets are present in the container where the filter is defined.
        # Validation has to be triggered in pre_build because all targets are not initialized until then.
        check_control_targets(control=self)

        # If targets aren't explicitly provided then try to target all figures on the page. In this case we don't
        # want to raise an error if the column is not found in a figure's data_frame, it will just be ignored.
        # This is the case when bool(self.targets) is False.
        # If a filter is used within a container and if targets aren't explicitly provided it will target all figures
        # within that container. Possibly in future this will change (which would be a breaking change).
        proposed_targets = self.targets or [
            model.id
            for model in cast(
                Iterable[FigureType], model_manager._get_models(FIGURE_MODELS, get_control_parent(control=self))
            )
        ]

        # TODO: Currently dynamic data functions require a default value for every argument. Even when there is a
        #  dataframe parameter, the default value is used when pre-build the filter, for example, to find the targets,
        #  column type (and hence selector) and initial values. There are three ways to handle this:
        #  1. (Current approach) - Propagate {} and use only default arguments value in the dynamic data function.
        #  2. Propagate values from the model_manager and relax the limitation of requiring argument default values.
        #  3. Skip the pre-build and do everything in the build method (if possible).
        #  Find more about the mentioned limitation at: https://github.com/mckinsey/vizro/pull/879/files#r1846609956
        # Even if the solution changes for dynamic data, static data should still use {} as the arguments here.
        multi_data_source_name_load_kwargs: list[tuple[DataSourceName, dict[str, Any]]] = [
            (cast(FigureType, model_manager[target])["data_frame"], {}) for target in proposed_targets
        ]

        target_to_data_frame = dict(zip(proposed_targets, data_manager._multi_load(multi_data_source_name_load_kwargs)))
        targeted_data = self._validate_targeted_data(
            target_to_data_frame, eagerly_raise_column_not_found_error=bool(self.targets)
        )
        self.targets = list(targeted_data.columns)

        # Set default selector according to column type and whether it's a hierarchical filter.
        self._column_type = self._validate_column_type(targeted_data)
        self.selector = self.selector or DEFAULT_SELECTORS[self._column_type]()
        self.selector.title = self.selector.title or self._single_filter_column.title()

        if isinstance(self.selector, DISALLOWED_SELECTORS[self._column_type]):
            raise ValueError(
                f"Chosen selector {type(self.selector).__name__} is not compatible with {self._column_type} column "
                f"'{self._single_filter_column}'."
            )

        # A filter is dynamic if its options/bounds are not manually set and at least one target uses dynamic data.
        # Note: min or max = 0 are falsey but must not be treated as "not set".
        if (
            self._column_type in _DYNAMIC_COLUMN_TYPES
            # TimePicker stays static (a time-of-day has no min/max bounds to derive from data). DateTimePicker
            # is dynamic through its date portion only; its time portion is likewise always the full day.
            and not isinstance(self.selector, TimePicker)
            and not getattr(self.selector, "options", [])
            and getattr(self.selector, "min", None) is None
            and getattr(self.selector, "max", None) is None
        ):
            for target_id in self.targets:
                data_source_name = cast(FigureType, model_manager[target_id])["data_frame"]
                if isinstance(data_manager[data_source_name], _DynamicData):
                    self._dynamic = True
                    self.selector._dynamic = True
                    break

        # TimePicker always has a default min/max specified so no need to handle it here.
        if _is_numerical_date_or_datetime_selector(self.selector):
            _min, _max = self._get_min_max(targeted_data)
            # Note that manually set self.selector.min/max = 0 are Falsey and should not be overwritten.
            if self.selector.min is None:
                self.selector.min = _min
            if self.selector.max is None:
                self.selector.max = _max
        elif _is_categorical_selector(self.selector):
            self.selector.options = self.selector.options or self._get_options(targeted_data)
        elif _is_hierarchical_selector(self.selector):
            self.selector.options = self.selector.options or self._get_hierarchical_options(target_to_data_frame)
            if self.selector.full_path:
                self._validate_hierarchical_options_depth(self.selector.options)

        # Set default value for the selector if not explicitly provided.
        self.selector.value = get_selector_default_value(self.selector)

        # Set self._filter_function and self._filter_column. These are stored on the model (rather than kept as
        # locals) so the filtering logic can always be reapplied when the targets are refreshed, independently of
        # the selector's actions. Note self.column is deliberately left untouched: it holds the user-provided config
        # and is relied on elsewhere (e.g. _validate_column_type, _get_options) to detect hierarchical filters.
        if _is_range_selector(self.selector):
            self._filter_function = _filter_between
            self._filter_column = self._single_filter_column
        elif _is_hierarchical_selector(self.selector) and self.selector.full_path:
            # Path-mode hierarchical filters (full_path=True) match the full root-to-leaf path, so the action
            # needs every path column (in order) and the path-aware filter function. `multi` is bound in so the
            # function can disambiguate a flat scalar list (one path vs. separate entries).
            self._filter_function = functools.partial(_filter_hierarchical_isin, multi=self.selector.multi)
            self._filter_column = self.column
        else:
            # Leaf-mode hierarchical filters (full_path=False) behave like a flat categorical filter on the
            # last (leaf) column, matching by bare leaf value with `_filter_isin`.
            self._filter_function = _filter_isin
            self._filter_column = self._single_filter_column

        # The default action refreshes the filter's targets. The filtering logic itself (self._filter_function applied
        # to self._filter_column) is reapplied whenever the targets are refreshed, independently of this action.
        # So, overwriting selector.actions changes what happens on selector change without disabling the filtering.
        # We check model_fields_set (not falsiness) so that an explicit `selector=X(actions=None)` or
        # `selector=X(actions=[])` is honored as "do nothing on selector change" rather than being replaced by the
        # default. The filter value is still applied whenever its targets are refreshed by something else (e.g. a
        # Button running update_targets).
        if "actions" not in self.selector.model_fields_set:
            # Stash the direct control-sync targets so the post-pre_build finalization can compute the transitive mesh
            # (they are removed from self.targets by extract_control_targets above). Only stashed on the auto-built
            # path: explicit selector actions (else branch) intentionally drop control targets.
            self._synced_control_targets = targeted_controls
            # Mark this as running the generated default chain so finalization may subsume it (see the attribute doc).
            self._has_default_selector_actions = True
            build_default_control_selector_actions(
                selector=self.selector,
                targeted_controls=targeted_controls,
                targeted_figures=self.targets,
                update_targets_action_id=f"{FILTER_ACTION_PREFIX}_{self.id}",
            )
        else:
            # Explicit selector actions bypass the default sync chain, so any control targets were stripped without
            # generating a set_controls. Warn rather than silently drop them.
            warn_ignored_control_sync_targets(self, targeted_controls)

        # A set of properties unique to selector (inner object) that are not present in html.Div (outer build wrapper).
        # Creates _action_outputs and _action_inputs for forwarding properties to the underlying selector.
        # Example: "filter-id.options" is forwarded to "checklist.options".
        if selector_inner_component_properties := getattr(self.selector, "_inner_component_properties", None):
            self._selector_properties = set(selector_inner_component_properties) - set(html.Div().available_properties)

    @_log_call
    def build(self):
        # Cast is justified as the selector is set in pre_build and is not None.
        selector = cast(SelectorType, self.selector)

        # Wrap the selector in a Div so that the "guard" component can be added.
        selector_build_obj = html.Div(children=[selector.build()])

        # Add the guard component and set it to False. Let clientside callbacks to update it to True when needed.
        # For example when the filter value comes from the URL or when reset button is clicked.
        selector_build_obj.children.append(dcc.Store(id=f"{selector.id}_guard_actions_chain", data=False))

        if not self._dynamic:
            return html.Div(id=self.id, children=selector_build_obj, hidden=not self.visible)

        # Temporarily hide the selector's visible component(s) during the filter reloading process. Other components,
        # such as the title, remain visible because of the configuration: overlay_style={"visibility": "visible"} in
        # dcc.Loading. Each selector knows which of its built components form its visible surface (e.g. a Checklist may
        # add a select-all box, and a DateTimePicker's selector.id is a non-visual proxy dcc.Store whose inputs live in
        # a wrapper Div), so it exposes them via _dynamic_reload_hidden_ids; default to the selector's own id. Append
        # (rather than overwrite) "invisible" so any layout className on the target is preserved.
        for hidden_id in getattr(selector, "_dynamic_reload_hidden_ids", [selector.id]):
            component = selector_build_obj[hidden_id]
            existing_class = getattr(component, "className", "") or ""
            component.className = f"{existing_class} invisible".strip()

        # TODO: Align the (dynamic) object's return structure with the figure's components when the Dash bug is fixed.
        #  This means returning an empty "html.Div(id=self.id, className=...)" as a placeholder from Filter.build().
        #  Also, make selector.title visible when the filter is reloading.
        return dcc.Loading(
            id=self.id,
            children=selector_build_obj,
            color="grey",
            overlay_style={"visibility": "visible"},
            className="d-none" if not self.visible else "",
        )

    def _validate_targeted_data(
        self, target_to_data_frame: dict[ModelID, pd.DataFrame], eagerly_raise_column_not_found_error
    ) -> pd.DataFrame:
        target_to_series = {}

        # One code path for flat and hierarchical filters: `path_or_leaf` is always a list (a single name when
        # `column` is a str, or the ordered path when `column` is a list). We require every path name on the dataframe,
        # then take the leaf column `path_or_leaf[-1]` for the series used downstream.
        path_or_leaf = [self.column] if isinstance(self.column, str) else self.column
        leaf = path_or_leaf[-1]
        for target, data_frame in target_to_data_frame.items():
            missing = [c for c in path_or_leaf if c not in data_frame.columns]
            if not missing:
                # reset_index so that when we make a DataFrame out of all these pd.Series pandas doesn't try to align
                # the columns by index.
                target_to_series[target] = data_frame[leaf].reset_index(drop=True)
            elif eagerly_raise_column_not_found_error:
                if len(path_or_leaf) == 1:
                    raise ValueError(f"Selected column {path_or_leaf[0]} not found in dataframe for {target}.")
                raise ValueError(f"Selected column(s) {missing} not found in dataframe for {target}.")

        targeted_data = pd.DataFrame(target_to_series)
        if targeted_data.columns.empty:
            # Still raised when eagerly_raise_column_not_found_error=False.
            raise ValueError(
                f"Selected column {self._single_filter_column} not found in any dataframe for "
                f"{', '.join(target_to_data_frame.keys())}."
            )
        # TODO: Enable empty data_frame handling
        if targeted_data.empty:
            raise ValueError(
                f"Selected column {self._single_filter_column} does not contain anything in any dataframe for "
                f"{', '.join(target_to_data_frame.keys())}."
            )

        return targeted_data

    def _validate_column_type(
        self, targeted_data: pd.DataFrame
    ) -> Literal["hierarchical", "numerical", "categorical", "date", "datetime", "time", "boolean"]:
        is_boolean = targeted_data.apply(is_bool_dtype)
        is_numerical = targeted_data.apply(is_numeric_dtype)
        is_date = targeted_data.apply(is_datetime64_any_dtype)
        is_time = targeted_data.apply(lambda x: pd.api.types.infer_dtype(x, skipna=True) == "time")
        is_categorical = ~(is_boolean | is_numerical | is_date | is_time)

        if isinstance(self.column, list):
            return "hierarchical"
        if is_boolean.all():
            return "boolean"
        if is_numerical.all():
            return "numerical"
        if is_date.all():
            # Pure-date columns are all at midnight while datetime columns have at least one non-midnight time-of-day.
            has_time_component = targeted_data.apply(lambda col: (col.dropna().dt.time != dt_time.min).any()).any()
            return "datetime" if has_time_component else "date"
        if is_time.all():
            return "time"
        if is_categorical.all():
            return "categorical"

        raise ValueError(
            f"Inconsistent types detected in column {self._single_filter_column}. "
            "This column must have the same type for all targets."
        )

    @staticmethod
    def _get_min_max(
        targeted_data: pd.DataFrame,
        current_value: SingleValueType | MultiValueType | None = None,
    ) -> tuple[float, float] | tuple[pd.Timestamp, pd.Timestamp]:
        # Try to convert the current value to a datetime object. If it fails (like value=123), it will be left as is.
        # By default, DatePicker produces inputs in the following format: "YYYY-MM-DD".
        # "ISO8601" is used to enable the conversion process for custom DatePicker components and custom formats.
        if targeted_data.apply(is_datetime64_any_dtype).all():
            # The current value is naive, so compare in each column's wall-clock time.
            targeted_data = targeted_data.apply(lambda column: column.dt.tz_localize(None))
            with suppress(ValueError):
                current_value = pd.to_datetime(current_value, format="ISO8601")

        targeted_data = pd.concat([targeted_data, pd.Series(current_value)]).stack().dropna()  # noqa: PD013

        _min = targeted_data.min(axis=None)
        _max = targeted_data.max(axis=None)

        # Use item() to convert to convert scalar from numpy to Python type. This isn't needed during pre_build because
        # pydantic will coerce the type, but it is necessary in __call__ where we don't update model field values
        # and instead just pass straight to the Dash component.
        # However, in some cases _min and _max are already Python types and so item() call is not required.
        _min = _min if not hasattr(_min, "item") else _min.item()
        _max = _max if not hasattr(_max, "item") else _max.item()

        return _min, _max

    @staticmethod
    def _get_options(
        targeted_data: pd.DataFrame,
        current_value: SingleValueType | MultiValueType | None = None,
    ) -> list[Any]:
        # Try to convert the current value to a datetime object. If it fails (like value=123), it will be left as is.
        # By default, DatePicker produces inputs in the following format: "YYYY-MM-DD".
        # "ISO8601" is used to enable the conversion process for custom DatePicker components and custom formats.
        if targeted_data.apply(is_datetime64_any_dtype).all():
            # The current value is naive, so compare in each column's wall-clock time.
            targeted_data = targeted_data.apply(lambda column: column.dt.tz_localize(None))
            with suppress(ValueError):
                current_value = pd.to_datetime(current_value, format="ISO8601")

        # The dropna() isn't strictly required here but will be in future pandas versions when the behavior of stack
        # changes. See https://pandas.pydata.org/docs/whatsnew/v2.1.0.html#whatsnew-210-enhancements-new-stack.
        targeted_data = pd.concat([targeted_data, pd.Series(current_value)]).stack().dropna()  # noqa: PD013
        return sorted(set(targeted_data))

    def _validate_hierarchical_options_depth(self, options: dict[str, Any]) -> None:
        """Path mode only: every path in `options` must be exactly as deep as `column` is long.

        A full-path selection identifies a row across all `column` columns, so a ragged tree (a branch shorter or
        deeper than `len(column)`) cannot be addressed. Leaf mode (full_path=False) has no such restriction and
        supports arbitrary-depth trees. No-op for empty options (dynamically built options are always uniform).
        """
        expected = len(cast(list[str], self.column))
        for path in _iter_cascader_paths_depth_first(options):
            if len(path) != expected:
                raise ValueError(
                    f"For a hierarchical filter with full_path=True, every path in `options` must have exactly "
                    f"{expected} levels to match column={self.column!r}, but found path {path} with "
                    f"{len(path)} level(s). Use full_path=False to allow arbitrary-depth options."
                )

    def _get_hierarchical_options(
        self,
        target_to_data_frame: dict[ModelID, pd.DataFrame],
        current_value: Any = None,
    ) -> dict[str, Any]:
        """Build Cascader options from path columns; needs full dataframes (not the leaf-only `targeted_data`).

        When `current_value` is provided, any selection absent from the new tree is re-inserted so it stays valid
        after a data reload (mirroring the categorical dynamic-filter contract: the filter still applies, even if
        it now matches zero rows). The re-insertion strategy depends on the selector mode:

        * Path mode (full_path=True): `current_value` is a single path (`multi=False`) or a list of paths
          (`multi=True`). Each path carries its own branch context, so it is inserted directly where it belongs
          with no lookup of previous options.
        * Leaf mode (full_path=False): `current_value` is a single leaf (`multi=False`) or a list of leaves
          (`multi=True`). A bare leaf carries no branch context, so its previous path is looked up in the
          selector's current `options` and the leaf is restored there.
        """
        path_cols = list(cast(list[str], self.column))
        combined = pd.concat(
            [target_to_data_frame[target_id][path_cols] for target_id in self.targets],
            ignore_index=True,
        ).drop_duplicates()
        new_options = _dataframe_path_to_cascader_options(combined, path_cols)

        # None and an empty list mean "no selection"; a falsy leaf (0, False, "") is a real selection.
        if current_value is None or (isinstance(current_value, list) and not current_value):
            return new_options

        selector = cast(Cascader, self.selector)
        if selector.full_path:
            entries = (
                (current_value if isinstance(current_value, (list, tuple)) else [current_value])
                if selector.multi
                else [current_value]
            )
            present = _paths_in_tree(new_options)
            for entry in entries:
                if not isinstance(entry, (list, tuple)) or not entry:
                    continue
                if _normalize_cascader_path(entry) not in present:
                    _ensure_path_in_tree(new_options, list(entry))
            return new_options

        # Leaf mode: a bare leaf carries no branch context, so look up its previous path in the selector's prior
        # options and re-insert it (via `_ensure_path_in_tree`) so the selection survives a data reload.
        selected_leaves = current_value if isinstance(current_value, list) else [current_value]
        new_leaves = {path[-1] for path in _iter_cascader_paths_depth_first(new_options)}
        stale_leaves = {leaf for leaf in selected_leaves if leaf is not None and leaf not in new_leaves}
        if not stale_leaves:
            return new_options
        prev_options = getattr(self.selector, "options", None) or {}
        for path in _iter_cascader_paths_depth_first(prev_options):
            if path[-1] in stale_leaves:
                _ensure_path_in_tree(new_options, path)
        return new_options
