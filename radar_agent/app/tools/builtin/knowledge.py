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
        content = "\n\n".join(
            f"[{chunk.metadata.get('file_name')} #{chunk.metadata.get('chunk_index')}] {chunk.text[:1200]}"
            for chunk in chunks
        )
        return (content or "知识库中没有找到相关内容。", {"chunks": [chunk.model_dump() for chunk in chunks]})

    registry.add(search_knowledge)
    return search_knowledge
