"""任务派发领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DispatchService(BaseModuleService):
    MODULE = "dispatch"
    ENTITY = "任务单"
    OPERATION_TERM = "派发任务"
    ACTION_HOLD = None
    LIST_FIELDS = ["任务内容", "指派人员", "执行时段", "完成状态", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["任务内容", "指派人员", "执行时段"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"派发任务": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
