import unittest

from pydantic import ValidationError

from radar_agent.app.tools.builtin.chart import make_chart_tool
from radar_agent.app.tools.store import DataKind, DataStore


SAMPLE_CHART = {
    "categories": ["冰雹", "雷暴大风"],
    "series": [{"name": "次数", "data": [2, 1]}],
    "x_axis_name": "天气类型",
    "y_axis_name": "次数",
    "unit": "次",
}


class CreateChartTests(unittest.TestCase):
    def setUp(self):
        self.store = DataStore()
        self.data_ref = self.store.put({"kind": DataKind.VIEW, "source": "strong_convection", "payload": SAMPLE_CHART})
        self.create_chart = make_chart_tool(self.store)

    def invoke_chart(self, args: dict):
        return self.create_chart.invoke({
            "name": "create_chart",
            "args": args,
            "id": "chart-test",
            "type": "tool_call",
        })

    def test_chart_renders_view_data(self):
        result = self.invoke_chart({
            "data_ref": self.data_ref,
            "title": "冰雹次数",
            "chart_type": "bar",
        })
        self.assertEqual(result.content, "已生成图表：冰雹次数")
        self.assertEqual(result.artifact, {
            "type": "chart",
            "chart_type": "bar",
            "title": "冰雹次数",
            **SAMPLE_CHART,
        })

    def test_missing_data_ref(self):
        result = self.invoke_chart({
            "data_ref": "missing",
            "title": "冰雹次数",
            "chart_type": "bar",
        })
        self.assertEqual(result.content, "找不到该 data_ref。")
        self.assertIsNone(result.artifact)

    def test_query_data_ref_is_rejected(self):
        query_ref = self.store.put({"kind": DataKind.QUERY, "source": "strong_convection", "payload": {"sites": []}})
        result = self.invoke_chart({
            "data_ref": query_ref,
            "title": "冰雹次数",
            "chart_type": "bar",
        })
        self.assertEqual(result.content, "该 data_ref 不是展示数据，请先调用对应业务的视图工具。")
        self.assertIsNone(result.artifact)

    def test_invalid_chart_type(self):
        with self.assertRaises(ValidationError):
            self.invoke_chart({
                "data_ref": self.data_ref,
                "title": "冰雹次数",
                "chart_type": "scatter",
            })


if __name__ == "__main__":
    unittest.main()
