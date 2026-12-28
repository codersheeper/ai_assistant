from pydantic import BaseModel, Field
from langchain.tools import tool
from ..registry import registry


class SearchArgs(BaseModel):
    query: str = Field(description="检索问题或关键词。")
    top_k: int = Field(default=4, ge=1, le=10, description="最多返回片段数，默认 4。")


def make_search_tool(knowledge_base):
    @tool("search_knowledge", args_schema=SearchArgs, response_format="content_and_artifact")
    def search_knowledge(query: str, top_k: int = 4) -> tuple[str, dict]:
        """检索已入库知识，返回相关片段和来源。用于解释专业概念、产品、天气类型、系统用法，以及不确定的查询参数含义。"""
        chunks = knowledge_base.search(query, top_k)
        full = [c.model_dump() for c in chunks]
        content = "\n\n".join(f"[{c.metadata.get('file_name')} #{c.metadata.get('chunk_index')}] {c.text[:1200]}" for c in chunks)
        return (content or "知识库中没有找到相关内容。", {"chunks": full})
    registry._tools["search_knowledge"] = search_knowledge
    return search_knowledge
