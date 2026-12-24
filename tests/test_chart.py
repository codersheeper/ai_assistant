import json
import unittest

from pydantic import ValidationError

from radar_agent.app.tools.builtin.chart import create_chart


def invoke_chart(args: dict):
    return create_chart.invoke({
        "name": "create_chart",
        "args": args,
        "id": "chart-test",
        "type": "tool_call",
    })


class CreateChartTests(unittest.TestCase):
    def test_bar_chart_returns_specified_format(self):
        result = invoke_chart({
            "title": "冰雹次数",
            "chart_type": "bar",
            "categories": ["12-01", "12-02", "12-03"],
            "series": [{"name": "冰雹", "data": [3, 5, 2]}],
            "x_axis_name": "日期",
            "y_axis_name": "次数",
            "unit": "次",
        })

        print("content:", result.content)
        print("artifact:", json.dumps(result.artifact, ensure_ascii=False, indent=2))

        self.assertEqual(result.content, "已生成图表：冰雹次数")
        self.assertEqual(result.artifact, {
            "type": "chart",
            "chart_type": "bar",
            "title": "冰雹次数",
            "categories": ["12-01", "12-02", "12-03"],
            "series": [{"name": "冰雹", "data": [3, 5, 2]}],
            "x_axis_name": "日期",
            "y_axis_name": "次数",
            "unit": "次",
        })

    def test_series_length_must_match_categories(self):
        with self.assertRaises(ValueError):
            invoke_chart({
                "title": "冰雹次数",
                "chart_type": "line",
                "categories": ["12-01", "12-02"],
                "series": [{"name": "冰雹", "data": [3]}],
            })

    def test_invalid_chart_type(self):
        with self.assertRaises(ValidationError):
            invoke_chart({
                "title": "冰雹次数",
                "chart_type": "scatter",
                "categories": ["12-01"],
                "series": [{"name": "冰雹", "data": [3]}],
            })


if __name__ == "__main__":
    unittest.main()
