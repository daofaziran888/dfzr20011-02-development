"""物种观察领域服务：支持关联巡护路线。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class SpeciesService(BaseModuleService):
    MODULE = "species"
    ENTITY = "物种记录"
    OPERATION_TERM = "登记物种"
    ACTION_HOLD = None
    LIST_FIELDS = ["物种名称", "个体数量", "观察生境", "行为描述", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["物种名称", "个体数量", "观察生境"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"登记物种": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def create_with_route(self, values: dict[str, Any], route_id: int | None = None) -> tuple[dict[str, Any] | None, list[str]]:
        """创建物种观察记录并可选关联巡护路线。"""
        with store.edit(self.MODULE):
            entry, missing = self._create_entry(values)
            if entry and route_id:
                store.link_species_to_route(entry["id"], route_id)
        return entry, missing