"""岸线变化领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BanklineService(BaseModuleService):
    MODULE = "bankline"
    ENTITY = "岸线记录"
    OPERATION_TERM = "登记岸线"
    ACTION_HOLD = None
    LIST_FIELDS = ["观测点位", "变化类型", "变化幅度", "记录日期", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["观测点位", "变化类型", "变化幅度"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"登记岸线": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
