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
"""
Helpers to apply dashboard native filter default values to chart form_data.

Used by GET /api/v1/chart/{id}/data/?filters_dashboard_id={dashboard_id} to
produce the same effective query context as when the chart is rendered
inside the dashboard with default filters applied.
"""
from __future__ import annotations

import copy
import logging
from typing import Any

from superset.extensions import db
from superset.models.dashboard import Dashboard
from superset.utils import json

logger = logging.getLogger(__name__)

# Key in dashboard json_metadata for native filter configuration
NATIVE_FILTER_CONFIGURATION_KEY = "native_filter_configuration"


def get_dashboard_native_filter_extra_form_data(
    dashboard_id: int,
    chart_id: int,
) -> dict[str, Any] | None:
    """
    Build merged extra_form_data from a dashboard's native filter defaults
    that apply to the given chart.

    Returns None if dashboard not found, chart not on dashboard, or no
    applicable default filters. Otherwise returns a dict suitable for
    use as form_data["extra_form_data"] before calling merge_extra_form_data.
    """
    dashboard = db.session.query(Dashboard).filter_by(id=dashboard_id).one_or_none()
    if not dashboard:
        return None

    # Chart must belong to this dashboard
    slice_ids = [s.id for s in dashboard.slices]
    if chart_id not in slice_ids:
        return None

    if not dashboard.json_metadata:
        return None

    try:
        metadata = json.loads(dashboard.json_metadata)
    except (TypeError, json.JSONDecodeError):
        return None

    native_filters = metadata.get(NATIVE_FILTER_CONFIGURATION_KEY)
    if not isinstance(native_filters, list):
        return None

    merged: dict[str, Any] = {}
    for nf in native_filters:
        if not isinstance(nf, dict):
            continue
        charts_in_scope = nf.get("chartsInScope")
        if not isinstance(charts_in_scope, list):
            continue
        # chartsInScope can be slice ids (int) or UUIDs (str); support both
        if chart_id not in charts_in_scope and str(chart_id) not in [
            str(x) for x in charts_in_scope
        ]:
            continue
        default_mask = nf.get("defaultDataMask") or {}
        extra = default_mask.get("extraFormData") or {}
        if not extra:
            continue
        _deep_merge_extra_form_data(merged, extra)

    return merged if merged else None


def _deep_merge_extra_form_data(
    target: dict[str, Any],
    source: dict[str, Any],
) -> None:
    """
    Merge source extraFormData into target in place.
    Lists (e.g. filters, adhoc_filters) are concatenated; dicts are merged.
    """
    for key, value in source.items():
        if value is None:
            continue
        if key in ("filters", "adhoc_filters") and isinstance(value, list):
            target.setdefault(key, []).extend(value)
        elif isinstance(value, dict) and key in target and isinstance(target[key], dict):
            _deep_merge_extra_form_data(target[key], value)
        else:
            target[key] = copy.deepcopy(value)


def apply_dashboard_filters_to_form_data(
    form_data: dict[str, Any],
    extra_form_data: dict[str, Any],
) -> None:
    """
    Apply dashboard default filter extra_form_data into form_data in place,
    using the same merge logic as the dashboard rendering pipeline.
    """
    if not extra_form_data:
        return
    form_data["extra_form_data"] = extra_form_data
    from superset.utils.core import merge_extra_form_data

    merge_extra_form_data(form_data)
