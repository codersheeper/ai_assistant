import json
import unittest

from radar_agent.app.tools.builtin.strong_convection import make_strong_convection_tool
from radar_agent.app.tools.store import DataKind, DataStore


SAMPLE_RESULT = {
    "status": "ok",
    "query": {"start_time": "1", "end_time": "2", "site": "Z9571", "weather_types": ["HI", "TS"]},
    "sites": [{
        "site_code": "Z9571",
        "total_count": 3,
        "weather_types": [
            {
                "type_code": "HI",
                "type_name": "冰雹",
                "count": 2,
                "start_time": "2026-12-01 08:00:00",
                "end_time": "2026-12-02 09:00:00",
                "timestamps": [1796083200, 1796173200],
            },
            {
                "type_code": "TS",
                "type_name": "雷暴大风",
                "count": 1,
                "start_time": "2026-12-01 10:00:00",
                "end_time": "2026-12-01 10:00:00",
                "timestamps": [1796090400],
            },
        ],
    }],
}


class FakeStrongConvectionService:
    def query_strong_convection_data(self, **kwargs):
        return SAMPLE_RESULT


class StrongConvectionToolTests(unittest.TestCase):
    def setUp(self):
        self.store = DataStore()
        self.query_tool, self.detail_tool, self.view_tool = make_strong_convection_tool(
            FakeStrongConvectionService(), self.store
        )
        self.query_ref = self.store.put({
            "kind": DataKind.QUERY,
            "source": "strong_convection",
            "payload": SAMPLE_RESULT,
        })

    def test_query_returns_summary_and_data_ref_without_timestamps(self):
        result = self.query_tool.invoke({
            "name": "query_strong_convection_data",
            "args": {"site": "Z9571", "start_time": 1, "end_time": 2},
            "id": "query-test",
            "type": "tool_call",
        })
        summary = json.loads(result.content)
        stored = self.store.get(summary["data_ref"])
        self.assertEqual(summary["kind"], DataKind.QUERY)
        self.assertNotIn("timestamps", result.content)
        self.assertEqual(stored["kind"], DataKind.QUERY)
        self.assertEqual(stored["payload"]["sites"][0]["weather_types"][0]["timestamps"], [1796083200, 1796173200])
        self.assertEqual(result.artifact["data_ref"], summary["data_ref"])

    def test_details_are_paginated(self):
        result = self.detail_tool.invoke({
            "name": "query_strong_convection_details",
            "args": {"data_ref": self.query_ref, "page": 1, "page_size": 2},
            "id": "detail-test",
            "type": "tool_call",
        })
        payload = json.loads(result.content)
        self.assertEqual(payload["total"], 3)
        self.assertEqual(len(payload["records"]), 2)
        self.assertEqual(payload["records"][0]["type_code"], "HI")

    def test_view_stores_generic_table_and_chart_data(self):
        result = self.view_tool.invoke({
            "name": "prepare_strong_convection_view",
            "args": {"data_ref": self.query_ref, "group_by": "day"},
            "id": "view-test",
            "type": "tool_call",
        })
        summary = json.loads(result.content)
        stored = self.store.get(summary["data_ref"])
        view = stored["payload"]
        self.assertEqual(summary["kind"], DataKind.VIEW)
        self.assertEqual(stored["kind"], DataKind.VIEW)
        self.assertEqual(view["columns"], ["日期", "冰雹", "雷暴大风"])
        self.assertEqual(view["rows"], [["2026-12-01", 1, 1], ["2026-12-02", 1, 0]])
        self.assertEqual(view["categories"], ["2026-12-01", "2026-12-02"])
        self.assertEqual(view["series"], [
            {"name": "冰雹", "data": [1, 1]},
            {"name": "雷暴大风", "data": [1, 0]},
        ])

    def test_view_rejects_non_query_ref(self):
        view_ref = self.store.put({"kind": DataKind.VIEW, "source": "strong_convection", "payload": {"columns": [], "rows": []}})
        result = self.view_tool.invoke({
            "name": "prepare_strong_convection_view",
            "args": {"data_ref": view_ref, "group_by": "day"},
            "id": "view-reject-test",
            "type": "tool_call",
        })
        self.assertEqual(result.content, "该 data_ref 不是强对流查询结果。")
        self.assertIsNone(result.artifact)


if __name__ == "__main__":
    unittest.main()
