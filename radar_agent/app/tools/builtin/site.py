import json

from langchain.tools import tool

from ...services.site import SiteQueryService
from ..registry import registry


def make_site_tool(service: SiteQueryService):
    @registry.register()
    @tool("query_sites", response_format="content_and_artifact")
    def query_sites() -> tuple[str, dict]:
        """查询可用雷达站点编号。用户询问有哪些站点，或后续查询缺少站点时调用。"""
        sites = service.query_sites()
        result = {"sites": sites}
        if not sites:
            return ("没有查询到雷达站点。", result)
        return (json.dumps(result, ensure_ascii=False), result)

    return query_sites
