import base64
import io
import sys

import pandas as pd
import pytest
from asserts import assert_component_equal
from dash import Output, dcc
from dash._callback_context import context_value
from dash._utils import AttributeDict

import vizro.models as vm
import vizro.plotly.express as px
from vizro import Vizro
from vizro.actions import export_data
from vizro.actions._actions_utils import CallbackTriggerDict
from vizro.managers import data_manager, model_manager


@pytest.fixture
def target_data_filter_and_parameter(request, gapminder):
    pop_filter, first_n_parameter = request.param
    data = gapminder
    if first_n_parameter:
        data = data.head(first_n_parameter)
    if pop_filter:
        data = data[data["pop"].between(pop_filter[0], pop_filter[1], inclusive="both")]
    return data


@pytest.fixture
def managers_one_page_without_graphs_one_button():
    """Instantiates a simple model_manager and data_manager with a page, and no graphs."""
    vm.Page(id="test_page", title="My first dashboard", components=[vm.Button(id="button")])
    Vizro._pre_build()


@pytest.fixture
def ctx_export_data(request):
    """Mock dash.ctx that represents filters applied."""
    targets, pop_filter = request.param
    mock_ctx = {
        "args_grouping": {
            "external": {
                "_controls": {
                    "filters": (
                        [
                            CallbackTriggerDict(
                                id="pop_filter",
                                property="value",
                                value=pop_filter,
                                str_id="pop_filter",
                                triggered=False,
                            )
                        ]
                        if pop_filter
                        else []
                    ),
                    "parameters": [],
                }
            }
        },
        "outputs_list": [
            {"id": {"action_id": "test_action", "target_id": target, "type": "download_dataframe"}, "property": "data"}
            for target in targets
        ],
    }

    context_value.set(AttributeDict(**mock_ctx))
    return context_value


@pytest.fixture
def ctx_export_data_filter_and_parameter(request):
    """Mock dash.ctx that represents filters and parameter applied."""
    targets, pop_filter, first_n_parameter = request.param
    mock_ctx = {
        "args_grouping": {
            "external": {
                "_controls": {
                    "filters": (
                        [
                            CallbackTriggerDict(
                                id="pop_filter",
                                property="value",
                                value=pop_filter,
                                str_id="pop_filter",
                                triggered=False,
                            )
                        ]
                        if pop_filter
                        else []
                    ),
                    "parameters": (
                        [
                            CallbackTriggerDict(
                                id="first_n_parameter",
                                property="value",
                                value=first_n_parameter,
                                str_id="first_n_parameter",
                                triggered=False,
                            )
                        ]
                        if first_n_parameter
                        else []
                    ),
                }
            }
        },
        "outputs_list": [
            {"id": {"action_id": "test_action", "target_id": target, "type": "download_dataframe"}, "property": "data"}
            for target in targets
        ],
    }

    context_value.set(AttributeDict(**mock_ctx))
    return context_value


@pytest.fixture
def config_for_testing_all_components_with_actions(request, standard_px_chart, ag_grid_with_id):
    """Instantiates managers with one page that contains a graph, an AG Grid table and an export_data button."""
    # If the fixture is parametrised set the targets. Otherwise, set export_data without targets.
    export_data_action_function = (
        export_data(id="export_data_action", targets=request.param)
        if hasattr(request, "param") and request.param is not None
        else export_data(id="export_data_action")
    )

    vm.Page(
        title="title",
        components=[
            vm.Graph(
                id="scatter_chart",
                figure=standard_px_chart,
            ),
            vm.Table(id="ag_grid", figure=ag_grid_with_id),
            vm.Button(
                id="export_data_button",
                actions=[
                    export_data_action_function,
                    export_data(id="not_first_in_chain_export_data_action"),
                ],
                icon="download",
            ),
        ],
    )

    Vizro._pre_build()


@pytest.fixture
def expected_transformed_outputs(request):
    return {
        f"download_dataframe_{target}": Output(
            {"action_id": "export_data_action", "target_id": target, "type": "download_dataframe"}, "data"
        )
        for target in request.param
    }


@pytest.fixture
def expected_first_in_chain_dash_components(request):
    # export_data shows a "progress" notification, so its dash_components also include the two stores that back the
    # client-side progress toast (_progress_notification_object and _action_parameters). The
    # _progress_notification_object `data` carries a generated notification id (the _action_parameters `data` holds
    # parameter names), so tests strip `data` when comparing.
    return [
        dcc.Store(id="export_data_action_finished"),
        dcc.Store(id="export_data_action_guarded_trigger"),
        dcc.Store(id="export_data_action_progress_notification_object"),
        dcc.Store(id="export_data_action_action_parameters"),
    ] + [
        dcc.Download(id={"type": "download_dataframe", "action_id": "export_data_action", "target_id": target})
        for target in request.param
    ]


@pytest.fixture
def expected_not_first_in_chain_dash_components(request):
    return [
        dcc.Store(id="not_first_in_chain_export_data_action_finished"),
        dcc.Store(id="not_first_in_chain_export_data_action_progress_notification_object"),
        dcc.Store(id="not_first_in_chain_export_data_action_action_parameters"),
        dcc.Download(
            id={
                "type": "download_dataframe",
                "action_id": "not_first_in_chain_export_data_action",
                "target_id": "scatter_chart",
            }
        ),
        dcc.Download(
            id={
                "type": "download_dataframe",
                "action_id": "not_first_in_chain_export_data_action",
                "target_id": "ag_grid",
            }
        ),
    ]


@pytest.mark.usefixtures("config_for_testing_all_components_with_actions")
class TestExportDataInstantiation:
    """Tests export data outputs and dash_components."""

    @pytest.mark.parametrize(
        "config_for_testing_all_components_with_actions, expected_transformed_outputs",
        [
            # targets are not defined
            (None, ["scatter_chart", "ag_grid"]),
            # targets are defined
            ([], ["scatter_chart", "ag_grid"]),
            (["scatter_chart"], ["scatter_chart"]),
            (["scatter_chart", "ag_grid"], ["scatter_chart", "ag_grid"]),
        ],
        indirect=True,
    )
    def test_export_data_outputs(self, config_for_testing_all_components_with_actions, expected_transformed_outputs):
        result = model_manager["export_data_action"]._transformed_outputs
        assert result == expected_transformed_outputs

    @pytest.mark.parametrize(
        "config_for_testing_all_components_with_actions, expected_first_in_chain_dash_components",
        [
            # targets are not defined
            (None, ["scatter_chart", "ag_grid"]),
            # targets are defined
            ([], ["scatter_chart", "ag_grid"]),
            (["scatter_chart"], ["scatter_chart"]),
            (["scatter_chart", "ag_grid"], ["scatter_chart", "ag_grid"]),
        ],
        indirect=True,
    )
    def test_export_data_first_in_chain_dash_components(
        self, config_for_testing_all_components_with_actions, expected_first_in_chain_dash_components
    ):
        result_components = model_manager["export_data_action"]._dash_components
        # Strip `data` as the progress notification store payload carries a generated notification id.
        assert_component_equal(result_components, expected_first_in_chain_dash_components, keys_to_strip={"data"})

    def test_export_data_not_first_in_chain_dash_components(
        self, config_for_testing_all_components_with_actions, expected_not_first_in_chain_dash_components
    ):
        result_components = model_manager["not_first_in_chain_export_data_action"]._dash_components
        # Strip `data` as the progress notification store payload carries a generated notification id.
        assert_component_equal(result_components, expected_not_first_in_chain_dash_components, keys_to_strip={"data"})


@pytest.mark.usefixtures("managers_one_page_two_graphs_one_button")
class TestExportDataPreBuild:
    """Tests export data pre_build method."""

    def test_pre_build_no_targets(self):
        # Add action to relevant component
        model_manager["button"].actions = [export_data(id="test_action")]
        action = model_manager["test_action"]

        # Run pre_build method
        action.pre_build()

        # Check that targets are set to all figures on the page
        assert set(action.targets) == {"scatter_chart", "box_chart"}

    def test_pre_build_invalid_target(self):
        # Add action to relevant component
        model_manager["button"].actions = [export_data(id="test_action", targets=["invalid_target_id"])]
        action = model_manager["test_action"]

        with pytest.raises(ValueError, match=r"targets {'invalid_target_id'} are not valid figures on the page."):
            action.pre_build()

    def test_export_data_xlsx_without_required_libs_installed(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "openpyxl", None)
        monkeypatch.setitem(sys.modules, "xlswriter", None)

        with pytest.raises(
            ModuleNotFoundError, match=r"You must install either openpyxl or xlsxwriter to export to xlsx format."
        ):
            export_data(file_format="xlsx").pre_build()


class TestExportDataFunction:
    @pytest.mark.usefixtures("managers_one_page_without_graphs_one_button")
    @pytest.mark.parametrize("ctx_export_data", [([], None)], indirect=True)
    def test_no_graphs_no_targets(self, ctx_export_data):
        # Add action to relevant component
        model_manager["button"].actions = [export_data(id="test_action")]

        # Run action by picking the above added action function and executing it with ()
        result = model_manager["test_action"].function(_controls=None)
        expected = {}

        assert result == expected

    @pytest.mark.usefixtures("managers_one_page_two_graphs_one_button")
    @pytest.mark.parametrize("ctx_export_data", [(["scatter_chart", "box_chart"], None)], indirect=True)
    def test_graphs_no_targets(self, ctx_export_data, gapminder_2007):
        # Add action to relevant component
        model_manager["button"].actions = [export_data(id="test_action")]
        action = model_manager["test_action"]
        action.pre_build()

        # Run action by picking the above added action function and executing it with ()
        result = action.function(_controls=None)
        expected = {
            "download_dataframe_scatter_chart": {
                "filename": "scatter_chart.csv",
                "content": gapminder_2007.to_csv(index=False),
                "type": None,
                "base64": False,
            },
            "download_dataframe_box_chart": {
                "filename": "box_chart.csv",
                "content": gapminder_2007.to_csv(index=False),
                "type": None,
                "base64": False,
            },
        }

        assert result == expected

    @pytest.mark.usefixtures("managers_one_page_two_graphs_one_button")
    @pytest.mark.parametrize("ctx_export_data", [(["scatter_chart"], None)], indirect=True)
    def test_one_target(self, ctx_export_data, gapminder_2007):
        # Add action to relevant component
        model_manager["button"].actions = [export_data(id="test_action", targets=["scatter_chart"])]
        action = model_manager["test_action"]
        action.pre_build()

        # Run action by picking the above added action function and executing it with ()
        result = action.function(_controls=None)
        expected = {
            "download_dataframe_scatter_chart": {
                "filename": "scatter_chart.csv",
                "content": gapminder_2007.to_csv(index=False),
                "type": None,
                "base64": False,
            }
        }

        assert result == expected

    @pytest.mark.usefixtures("vizro_app")
    @pytest.mark.parametrize("ctx_export_data", [(["tz_chart"], None)], indirect=True)
    def test_xlsx_timezone_aware_column(self, ctx_export_data):
        # Excel has no timezones, so the local time is written.
        pytest.importorskip("openpyxl")
        df = pd.DataFrame({"when": pd.date_range("2026-01-01 09:00", periods=2, tz="Europe/Madrid"), "x": [1, 2]})
        vm.Page(
            title="Page",
            components=[
                vm.Graph(id="tz_chart", figure=px.scatter(df, x="when", y="x")),
                vm.Button(actions=export_data(id="test_action", targets=["tz_chart"], file_format="xlsx")),
            ],
        )

        result = model_manager["test_action"].function(_controls=None)

        content = base64.b64decode(result["download_dataframe_tz_chart"]["content"])
        expected = pd.DataFrame({"when": pd.date_range("2026-01-01 09:00", periods=2), "x": [1, 2]})
        pd.testing.assert_frame_equal(pd.read_excel(io.BytesIO(content)), expected, check_dtype=False)
        # The original data is unchanged.
        assert str(df["when"].dt.tz) == "Europe/Madrid"

    @pytest.mark.usefixtures("managers_one_page_two_graphs_one_button")
    @pytest.mark.parametrize("ctx_export_data", [(["scatter_chart", "box_chart"], None)], indirect=True)
    def test_multiple_targets(self, ctx_export_data, gapminder_2007):
        # Add action to relevant component
        model_manager["button"].actions = [export_data(id="test_action", targets=["scatter_chart", "box_chart"])]

        # Run action by picking the above added action function and executing it with ()
        result = model_manager["test_action"].function(_controls=None)
        expected = {
            "download_dataframe_scatter_chart": {
                "filename": "scatter_chart.csv",
                "content": gapminder_2007.to_csv(index=False),
                "type": None,
                "base64": False,
            },
            "download_dataframe_box_chart": {
                "filename": "box_chart.csv",
                "content": gapminder_2007.to_csv(index=False),
                "type": None,
                "base64": False,
            },
        }

        assert result == expected

    @pytest.mark.usefixtures("managers_one_page_two_graphs_with_dynamic_data")
    @pytest.mark.parametrize(
        "ctx_export_data_filter_and_parameter, target_data_filter_and_parameter",
        [
            (
                [["scatter_chart", "box_chart"], [10**6, 10**7], None],
                [[10**6, 10**7], None],
            ),
            (
                [["scatter_chart", "box_chart"], None, 50],
                [None, 50],
            ),
            (
                [["scatter_chart", "box_chart"], [10**6, 10**7], 50],
                [[10**6, 10**7], 50],
            ),
        ],
        indirect=True,
    )
    def test_multiple_targets_with_filter_and_data_frame_parameter(
        self,
        ctx_export_data_filter_and_parameter,
        target_data_filter_and_parameter,
        gapminder_dynamic_first_n_last_n_function,
    ):
        # Adding dynamic data_frame to data_manager
        data_manager["gapminder_dynamic_first_n_last_n"] = gapminder_dynamic_first_n_last_n_function

        # Creating and adding a Filter object to the existing Page
        pop_filter = vm.Filter(column="pop", selector=vm.Slider(range=True, id="pop_filter"))
        model_manager["test_page"].controls = [pop_filter]
        # Adds a default _filter Action to the filter selector objects
        pop_filter.pre_build()

        # Creating and adding a Parameter object (data_frame function argument parametrizing) to the existing Page
        first_n_parameter = vm.Parameter(
            targets=["scatter_chart.data_frame.first_n", "box_chart.data_frame.first_n"],
            selector=vm.Slider(id="first_n_parameter", min=1, max=10, step=1, value=1),
        )
        model_manager["test_page"].controls.append(first_n_parameter)
        first_n_parameter.pre_build()

        # Add export_data action to relevant component
        model_manager["button"].actions = [export_data(id="test_action", targets=["scatter_chart", "box_chart"])]

        # Run action by picking the above added export_data action function and executing it with ()
        result = model_manager["test_action"].function(_controls=None)
        expected = {
            "download_dataframe_scatter_chart": {
                "filename": "scatter_chart.csv",
                "content": target_data_filter_and_parameter.to_csv(index=False),
                "type": None,
                "base64": False,
            },
            "download_dataframe_box_chart": {
                "filename": "box_chart.csv",
                "content": target_data_filter_and_parameter.to_csv(index=False),
                "type": None,
                "base64": False,
            },
        }

        assert result == expected
