"""预警阈值领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class WarningService(BaseModuleService):
    MODULE = "warning"
    ENTITY = "阈值配置"
    OPERATION_TERM = "配置阈值"
    ACTION_HOLD = None
    LIST_FIELDS = ["监测指标", "预警上限", "预警下限", "接收人员", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["监测指标", "预警上限", "预警下限"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"配置阈值": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
