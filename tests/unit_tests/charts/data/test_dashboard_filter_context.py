# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
"""Unit tests for dashboard_filter_context."""
import json
from unittest.mock import MagicMock, patch

import pytest

from superset.charts.data.dashboard_filter_context import (
    get_dashboard_native_filter_extra_form_data,
    apply_dashboard_filters_to_form_data,
)


def test_get_dashboard_native_filter_extra_form_data_no_dashboard():
    """Returns None when dashboard does not exist."""
    with patch("superset.charts.data.dashboard_filter_context.db") as mock_db:
        mock_db.session.query.return_value.filter_by.return_value.one_or_none.return_value = (
            None
        )
        result = get_dashboard_native_filter_extra_form_data(999, 1)
    assert result is None


def test_get_dashboard_native_filter_extra_form_data_chart_not_on_dashboard():
    """Returns None when chart is not on the dashboard."""
    dashboard = MagicMock()
    dashboard.slices = [MagicMock(id=2), MagicMock(id=3)]
    dashboard.json_metadata = None

    with patch("superset.charts.data.dashboard_filter_context.db") as mock_db:
        mock_db.session.query.return_value.filter_by.return_value.one_or_none.return_value = (
            dashboard
        )
        result = get_dashboard_native_filter_extra_form_data(1, 1)
    assert result is None


def test_get_dashboard_native_filter_extra_form_data_no_metadata():
    """Returns None when dashboard has no json_metadata."""
    dashboard = MagicMock()
    dashboard.slices = [MagicMock(id=1)]
    dashboard.json_metadata = None

    with patch("superset.charts.data.dashboard_filter_context.db") as mock_db:
        mock_db.session.query.return_value.filter_by.return_value.one_or_none.return_value = (
            dashboard
        )
        result = get_dashboard_native_filter_extra_form_data(1, 1)
    assert result is None


def test_get_dashboard_native_filter_extra_form_data_empty_native_filters():
    """Returns None when native_filter_configuration is empty."""
    dashboard = MagicMock()
    dashboard.slices = [MagicMock(id=1)]
    dashboard.json_metadata = json.dumps({"native_filter_configuration": []})

    with patch("superset.charts.data.dashboard_filter_context.db") as mock_db:
        mock_db.session.query.return_value.filter_by.return_value.one_or_none.return_value = (
            dashboard
        )
        result = get_dashboard_native_filter_extra_form_data(1, 1)
    assert result is None


def test_get_dashboard_native_filter_extra_form_data_chart_not_in_scope():
    """Returns None when chart is not in any filter's chartsInScope."""
    dashboard = MagicMock()
    dashboard.slices = [MagicMock(id=1)]
    dashboard.json_metadata = json.dumps({
        "native_filter_configuration": [
            {
                "chartsInScope": [2, 3],
                "defaultDataMask": {
                    "extraFormData": {"filters": [{"col": "country", "op": "IN", "val": ["US"]}]},
                },
            },
        ],
    })

    with patch("superset.charts.data.dashboard_filter_context.db") as mock_db:
        mock_db.session.query.return_value.filter_by.return_value.one_or_none.return_value = (
            dashboard
        )
        result = get_dashboard_native_filter_extra_form_data(1, 1)
    assert result is None


def test_get_dashboard_native_filter_extra_form_data_merged_extra_form_data():
    """Returns merged extraFormData from filters that scope to the chart."""
    dashboard = MagicMock()
    dashboard.slices = [MagicMock(id=1)]
    dashboard.json_metadata = json.dumps({
        "native_filter_configuration": [
            {
                "chartsInScope": [1],
                "defaultDataMask": {
                    "extraFormData": {
                        "filters": [{"col": "country", "op": "IN", "val": ["US"]}],
                    },
                },
            },
        ],
    })

    with patch("superset.charts.data.dashboard_filter_context.db") as mock_db:
        mock_db.session.query.return_value.filter_by.return_value.one_or_none.return_value = (
            dashboard
        )
        result = get_dashboard_native_filter_extra_form_data(1, 1)
    assert result is not None
    assert "filters" in result
    assert result["filters"] == [{"col": "country", "op": "IN", "val": ["US"]}]


def test_apply_dashboard_filters_to_form_data_empty_extra():
    """No-op when extra_form_data is empty."""
    form_data = {"adhoc_filters": []}
    apply_dashboard_filters_to_form_data(form_data, {})
    assert "extra_form_data" not in form_data


def test_apply_dashboard_filters_to_form_data_merges_extra():
    """Sets extra_form_data and calls merge_extra_form_data."""
    form_data = {"adhoc_filters": []}
    extra = {"filters": [{"col": "x", "op": "==", "val": 1}]}
    with patch(
        "superset.charts.data.dashboard_filter_context.merge_extra_form_data"
    ) as mock_merge:
        apply_dashboard_filters_to_form_data(form_data, extra)
    mock_merge.assert_called_once_with(form_data)
    # merge_extra_form_data pops extra_form_data, so it may be gone after call
    assert mock_merge.call_args[0][0] is form_data
