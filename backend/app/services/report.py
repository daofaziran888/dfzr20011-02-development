"""月度简报领域服务：汇总污染事件和整改督办数据。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class ReportService(BaseModuleService):
    MODULE = "report"
    ENTITY = "简报"
    OPERATION_TERM = "签发简报"
    ACTION_HOLD = None
    LIST_FIELDS = ["简报周期", "覆盖河段", "异常项数", "签发人员", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["简报周期", "覆盖河段", "异常项数"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"签发简报": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def generate_from_pollutions(self, period: str, river_section: str, issuer: str) -> dict[str, Any]:
        """从污染事件和整改督办汇总生成简报。"""
        pollutions = store.rows("pollution")
        rectifies = store.rows("rectify")
        confirmed_pollutions = [p for p in pollutions if p.get("status") == "已确认"]
        pending_rectifies = [r for r in rectifies if r.get("status") in ("草稿", "待确认")]
        with store.edit(self.MODULE):
            return self._create_entry({
                "简报周期": period,
                "覆盖河段": river_section,
                "异常项数": str(len(confirmed_pollutions) + len(pending_rectifies)),
                "签发人员": issuer,
                "登记编号": f"REPO-{len(store.rows(self.MODULE)) + 1:04d}",
                "负责人": issuer,
                "生效版本": "v1.0",
                "备注说明": f"本期确认污染事件{len(confirmed_pollutions)}件，待整改{len(pending_rectifies)}件",
            })