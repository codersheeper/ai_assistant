import json
import logging
from datetime import datetime
from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ...services.strong_convection import (
    SHANGHAI,
    StrongConvectionQueryService,
    aggregate_strong_convection,
    list_strong_convection_records,
    summarize_strong_convection,
)
from ..registry import registry
from ..store import DataKind, DataStore

logger = logging.getLogger(__name__)
SOURCE = "strong_convection"


class StrongConvectionArgs(BaseModel):
    site: str = Field(
        min_length=1,
        description="一个雷达站点编号，例如 Z9571。一次只传一个站点。",
    )
    start_time: int = Field(description="开始时间，Unix 秒。")
    end_time: int = Field(description="结束时间，Unix 秒。")
    weather_types: list[Literal["HI", "HR", "TS", "TVS"]] | None = Field(
        default=None,
        description="天气类型：HI 冰雹、HR 强降水、TS 雷暴大风、TVS 龙卷。不传表示全部。",
    )


class StrongConvectionViewArgs(BaseModel):
    data_ref: str = Field(description="query_strong_convection_data 返回的 data_ref。")
    group_by: Literal["type", "day", "site"] = Field(
        default="type",
        description="聚合方式：type 按天气类型，day 按天，site 按站点。默认 type。",
    )


class StrongConvectionDetailArgs(BaseModel):
    data_ref: str = Field(description="query_strong_convection_data 返回的 data_ref。")
    site_code: str | None = Field(default=None, description="只查看该站点的明细，不传则不过滤。")
    weather_type: Literal["HI", "HR", "TS", "TVS"] | None = Field(
        default=None,
        description="只查看该天气类型的明细，不传则不过滤。",
    )
    page: int = Field(default=1, ge=1, description="页码，从 1 开始。默认 1。")
    page_size: int = Field(default=20, ge=1, le=50, description="每页条数，最多 50。默认 20。")


def make_strong_convection_tool(service: StrongConvectionQueryService, store: DataStore):
    @registry.register()
    @tool(
        "query_strong_convection_data",
        args_schema=StrongConvectionArgs,
        response_format="content_and_artifact",
    )
    def query_strong_convection_data(
        site: str,
        start_time: int,
        end_time: int,
        weather_types: list[Literal["HI", "HR", "TS", "TVS"]] | None = None,
    ) -> tuple[str, dict]:
        """查询单个站点在指定时间范围内的强对流统计。适用于询问是否出现、次数、类型和起止时间。需要站点编号和 Unix 秒时间；多站点分别调用。返回摘要和 data_ref，不含发生时刻明细。"""
        logger.info("query_strong_convection_data %s", json.dumps({
            "site": site,
            "start_time": datetime.fromtimestamp(start_time, SHANGHAI).strftime("%Y-%m-%d %H:%M:%S"),
            "end_time": datetime.fromtimestamp(end_time, SHANGHAI).strftime("%Y-%m-%d %H:%M:%S"),
            "weather_types": weather_types,
        }, ensure_ascii=False))
        result = service.query_strong_convection_data(
            site=site,
            start_time=str(start_time),
            end_time=str(end_time),
            weather_types=weather_types,
        )
        summary = summarize_strong_convection(result)
        logger.info("query_strong_convection_data result %s", json.dumps(summary, ensure_ascii=False))

        if not result["sites"]:
            return ("指定站点和时间范围内没有强对流天气记录。", result)

        data_ref = store.put({"kind": DataKind.QUERY, "source": SOURCE, "payload": result})
        summary["data_ref"] = data_ref
        summary["kind"] = DataKind.QUERY
        return (json.dumps(summary, ensure_ascii=False), {**result, "data_ref": data_ref})

    @registry.register()
    @tool(
        "query_strong_convection_details",
        args_schema=StrongConvectionDetailArgs,
        response_format="content_and_artifact",
    )
    def query_strong_convection_details(
        data_ref: str,
        site_code: str | None = None,
        weather_type: Literal["HI", "HR", "TS", "TVS"] | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[str, dict | None]:
        """按查询结果 data_ref 分页返回强对流发生时刻。仅在用户要看具体时次时调用。依赖 query_strong_convection_data 返回的 data_ref。"""
        logger.info("query_strong_convection_details %s", json.dumps({
            "data_ref": data_ref,
            "site_code": site_code,
            "weather_type": weather_type,
            "page": page,
            "page_size": page_size,
        }, ensure_ascii=False))
        try:
            item = store.get(data_ref)
        except KeyError:
            return ("找不到该 data_ref。", None)
        if item["kind"] != DataKind.QUERY or item["source"] != SOURCE:
            return ("该 data_ref 不是强对流查询结果。", None)
        records = list_strong_convection_records(item["payload"], site_code, weather_type)
        start = (page - 1) * page_size
        payload = {
            "data_ref": data_ref,
            "total": len(records),
            "page": page,
            "page_size": page_size,
            "records": records[start:start + page_size],
        }
        return (json.dumps(payload, ensure_ascii=False), payload)

    @registry.register()
    @tool(
        "prepare_strong_convection_view",
        args_schema=StrongConvectionViewArgs,
        response_format="content_and_artifact",
    )
    def prepare_strong_convection_view(
        data_ref: str,
        group_by: str = "type",
    ) -> tuple[str, dict | None]:
        """将强对流查询结果聚合为表格和图表可用的展示数据。用户要求制表或制图时调用。依赖查询工具返回的 data_ref，并返回新的展示用 data_ref。"""
        logger.info("prepare_strong_convection_view %s", json.dumps({
            "data_ref": data_ref,
            "group_by": group_by,
        }, ensure_ascii=False))
        try:
            item = store.get(data_ref)
        except KeyError:
            return ("找不到该 data_ref。", None)
        if item["kind"] != DataKind.QUERY or item["source"] != SOURCE:
            return ("该 data_ref 不是强对流查询结果。", None)
        view = aggregate_strong_convection(item["payload"], group_by)
        view_ref = store.put({"kind": DataKind.VIEW, "source": SOURCE, "payload": view})
        summary = {
            "data_ref": view_ref,
            "kind": DataKind.VIEW,
            "group_by": group_by,
            "columns": view["columns"],
            "row_count": len(view["rows"]),
        }
        return (json.dumps(summary, ensure_ascii=False), {**view, "data_ref": view_ref})

    return query_strong_convection_data, query_strong_convection_details, prepare_strong_convection_view
