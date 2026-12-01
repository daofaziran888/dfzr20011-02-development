"""现场影像领域服务：影像可绑定到水质采样或岸线变化记录。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class PhotoService(BaseModuleService):
    MODULE = "photo"
    ENTITY = "影像记录"
    OPERATION_TERM = "归档影像"
    ACTION_HOLD = None
    LIST_FIELDS = ["拍摄位置", "拍摄时间", "图片描述", "分类标签", "样瓶编号", "拍摄角度", "来源", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["拍摄位置", "拍摄时间", "图片描述"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"归档影像": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def link_to_sample(self, photo_id: int, sample_id: int) -> bool:
        """将影像绑定到水质采样记录。"""
        photo = store.find(self.MODULE, photo_id)
        sample = store.find("water_sample", sample_id)
        if photo is None or sample is None:
            return False
        store.link_photo_to_sample(photo_id, sample_id)
        return True

    def link_to_bankline(self, photo_id: int, bankline_id: int) -> bool:
        """将影像绑定到岸线变化记录。"""
        photo = store.find(self.MODULE, photo_id)
        bankline = store.find("bankline", bankline_id)
        if photo is None or bankline is None:
            return False
        store.link_photo_to_bankline(photo_id, bankline_id)
        return True