import unittest

from pydantic import ValidationError

from radar_agent.app.tools.builtin.table import create_table


def invoke_table(args: dict):
    return create_table.invoke({
        "name": "create_table",
        "args": args,
        "id": "table-test",
        "type": "tool_call",
    })


class CreateTableTests(unittest.TestCase):
    def test_table_returns_specified_format(self):
        result = invoke_table({
            "title": "冰雹记录",
            "columns": ["日期", "次数"],
            "rows": [["12-01", 3], ["12-02", 5], ["12-03", 2]],
        })

        self.assertEqual(result.content, "已生成表格：冰雹记录")
        self.assertEqual(result.artifact, {
            "type": "table",
            "title": "冰雹记录",
            "columns": ["日期", "次数"],
            "rows": [["12-01", 3], ["12-02", 5], ["12-03", 2]],
        })

    def test_row_length_must_match_columns(self):
        with self.assertRaises(ValueError):
            invoke_table({
                "title": "冰雹记录",
                "columns": ["日期", "次数"],
                "rows": [["12-01"]],
            })

    def test_empty_columns(self):
        with self.assertRaises(ValidationError):
            invoke_table({
                "title": "冰雹记录",
                "columns": [],
                "rows": [["12-01", 3]],
            })


if __name__ == "__main__":
    unittest.main()
