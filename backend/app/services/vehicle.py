"""巡护船艇领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class VehicleService(BaseModuleService):
    MODULE = "vehicle"
    ENTITY = "船艇记录"
    OPERATION_TERM = "登记出航"
    ACTION_HOLD = None
    LIST_FIELDS = ["船艇编号", "船艇类型", "巡航里程", "油料余量", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["船艇编号", "船艇类型", "巡航里程"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"登记出航": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
