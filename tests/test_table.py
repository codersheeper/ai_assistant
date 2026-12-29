import unittest

from pydantic import ValidationError

from radar_agent.app.tools.builtin.table import make_table_tool
from radar_agent.app.tools.store import DataKind, DataStore


SAMPLE_TABLE = {
    "columns": ["站点", "天气类型", "次数"],
    "rows": [["Z9571", "冰雹", 2], ["Z9571", "雷暴大风", 1]],
}


class CreateTableTests(unittest.TestCase):
    def setUp(self):
        self.store = DataStore()
        self.data_ref = self.store.put({"kind": DataKind.VIEW, "source": "strong_convection", "payload": SAMPLE_TABLE})
        self.create_table = make_table_tool(self.store)

    def invoke_table(self, args: dict):
        return self.create_table.invoke({
            "name": "create_table",
            "args": args,
            "id": "table-test",
            "type": "tool_call",
        })

    def test_table_renders_view_data(self):
        result = self.invoke_table({
            "data_ref": self.data_ref,
            "title": "冰雹记录",
        })
        self.assertEqual(result.content, "已生成表格：冰雹记录")
        self.assertEqual(result.artifact, {
            "type": "table",
            "title": "冰雹记录",
            "columns": SAMPLE_TABLE["columns"],
            "rows": SAMPLE_TABLE["rows"],
        })

    def test_missing_data_ref(self):
        result = self.invoke_table({"data_ref": "missing", "title": "冰雹记录"})
        self.assertEqual(result.content, "找不到该 data_ref。")
        self.assertIsNone(result.artifact)

    def test_query_data_ref_is_rejected(self):
        query_ref = self.store.put({"kind": DataKind.QUERY, "source": "strong_convection", "payload": {"sites": []}})
        result = self.invoke_table({"data_ref": query_ref, "title": "冰雹记录"})
        self.assertEqual(result.content, "该 data_ref 不是展示数据，请先调用对应业务的视图工具。")
        self.assertIsNone(result.artifact)

    def test_empty_title(self):
        with self.assertRaises(ValidationError):
            self.invoke_table({"data_ref": self.data_ref, "title": ""})


if __name__ == "__main__":
    unittest.main()
