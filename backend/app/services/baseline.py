"""本底调查领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BaselineService(BaseModuleService):
    MODULE = "baseline"
    ENTITY = "调查记录"
    OPERATION_TERM = "登记调查"
    ACTION_HOLD = None
    LIST_FIELDS = ["调查区域", "调查方法", "调查人员", "调查日期", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["调查区域", "调查方法", "调查人员"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"登记调查": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
