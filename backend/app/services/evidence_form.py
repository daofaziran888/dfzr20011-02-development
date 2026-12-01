"""样瓶取证领域服务：证据单取证夹、补拍任务、巡护签认、审核签阅与回执。

业务规则：
- 瓶签照（B*）和采样点照（P*）必须属于同一瓶；跨瓶影像不能并入审核，也不能占用补拍任务。
- 影像经巡护员签认后才可供审核；审核员签阅后出具回执，回执只列实际签阅的影像和签阅者。
- 初审受理边界：同瓶的瓶签＋采样点各至少一张合规影像即可受理，不被未回传的补拍任务阻塞。
- 初审回执出具后，后续签阅一律记作补验并关联初审回执；既有回执与已阅记录不可改写。
- 补拍任务未回传完整时必须可辨认（待回传/部分回传），回传完整并签认后进入同轮待核。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

ANGLE_CATEGORIES = {"B": "瓶签", "P": "采样点"}
REQUIRED_CATEGORIES = ["瓶签", "采样点"]
TASK_OPEN = "待回传"
TASK_PARTIAL = "部分回传"
TASK_DONE = "已回传"


def angle_category(angle: str) -> str | None:
    """拍摄角度编码 → 角度类别：B* 为瓶签，P* 为采样点。"""
    code = (angle or "").strip().upper()
    return ANGLE_CATEGORIES.get(code[:1]) if code else None


class EvidenceFormService(BaseModuleService):
    MODULE = "evidence_form"
    ENTITY = "样瓶证据单"
    LIST_FIELDS = ["样瓶编号", "采样点", "采样日期", "需拍角度", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["样瓶编号", "采样点", "采样日期"]
    STATUS_ORDER = ["草稿", "待复核", "已受理", "已归档"]
    ACTION_RULES = {"提交送审": "待复核", "归档证据单": "已归档"}

    # ── 取证夹视图 ──

    def folder(self, form_id: int) -> dict[str, Any] | None:
        """手机端取证夹：已有照片、还需补拍的角度、待核/已阅列表与审核回执。"""
        form = self.get_entry(form_id)
        if form is None:
            return None
        bottle = form.get("样瓶编号", "")
        signs = form.get("signs", {})
        photos = [self._photo_view(row, signs) for row in self._bottle_photos(bottle)]
        covered = {p["角度类别"] for p in photos if p["角度类别"]}
        missing = [c for c in REQUIRED_CATEGORIES if c not in covered]
        tasks = form.get("reshoot_tasks", [])
        open_angles = [
            angle
            for task in tasks if task.get("status") != TASK_DONE
            for angle in task.get("angles", []) if angle not in task.get("delivered", {})
        ]
        return {
            "form": {
                field: form.get(field)
                for field in ["id", "样瓶编号", "采样点", "采样日期", "需拍角度", "status", "登记编号", "负责人"]
            },
            "photos": photos,
            "missing_angles": missing,
            "outstanding_angles": sorted(set(missing) | set(open_angles)),
            "reshoot_tasks": tasks,
            "pending_review": [p["id"] for p in photos if p["可供审核"] and not p["已审核"]],
            "viewed": [p["id"] for p in photos if p["已审核"]],
            "receipts": form.get("receipts", []),
        }

    def _bottle_photos(self, bottle: str) -> list[dict[str, Any]]:
        return [row for row in store.rows("photo") if row.get("样瓶编号") == bottle]

    @staticmethod
    def _photo_view(row: dict[str, Any], signs: dict[str, Any]) -> dict[str, Any]:
        sign = signs.get(str(row["id"]))
        return {
            "id": row["id"],
            "登记编号": row.get("登记编号", ""),
            "拍摄角度": row.get("拍摄角度", ""),
            "角度类别": angle_category(row.get("拍摄角度", "")),
            "拍摄时间": row.get("拍摄时间", ""),
            "来源": row.get("来源", "手机"),
            "巡护签认": row.get("巡护签认", ""),
            "可供审核": bool(row.get("巡护签认")),
            "已审核": sign is not None,
            "审核人": sign["signed_by"] if sign else "",
            "签阅回执": sign["receipt"] if sign else "",
        }

    # ── 补拍任务 ──

    def issue_reshoot(self, form_id: int, angles: list[str], assignee: str) -> tuple[dict[str, Any] | None, str]:
        """从证据单签发补拍任务，现场影像领取后回传。"""
        angles = [a.strip() for a in angles if a.strip() in REQUIRED_CATEGORIES]
        if not angles:
            return None, f"补拍角度须为：{'、'.join(REQUIRED_CATEGORIES)}"
        if not assignee.strip():
            return None, "缺少指派人员"
        with store.edit(self.MODULE):
            form = self.get_entry(form_id)
            if form is None:
                return None, f"样瓶证据单 {form_id} 不存在"
            if form.get("status") == "已归档":
                return None, "证据单已归档，不能签发补拍任务"
            tasks = form.setdefault("reshoot_tasks", [])
            task = {
                "task_id": f"RT-{form_id:04d}-{len(tasks) + 1}",
                "angles": angles,
                "delivered": {},
                "status": TASK_OPEN,
                "指派人员": assignee.strip(),
            }
            tasks.append(task)
            store.create_reshoot_dispatch(form, task)
        return task, f"补拍任务 {task['task_id']} 已签发，现场影像可领取"

    def deliver_reshoot(self, form_id: int, task_id: str, photo_id: int) -> tuple[dict[str, Any] | None, str]:
        """影像端回传补拍：同一任务只能关联本瓶当天拍摄的影像。"""
        with store.edit(self.MODULE):
            form = self.get_entry(form_id)
            if form is None:
                return None, f"样瓶证据单 {form_id} 不存在"
            bottle = form.get("样瓶编号", "")
            photo = store.find("photo", photo_id)
            if photo is None:
                return None, f"影像 {photo_id} 不存在"
            if photo.get("样瓶编号") != bottle:
                return None, (
                    f"影像 {photo.get('登记编号', photo_id)} 属于样瓶 "
                    f"{photo.get('样瓶编号') or '未标注'}，不能关联到 {bottle} 的补拍任务"
                )
            if form.get("采样日期") and photo.get("拍摄时间") and photo["拍摄时间"] != form["采样日期"]:
                return None, f"补拍影像须为 {form['采样日期']} 当天拍摄"
            task = next((t for t in form.get("reshoot_tasks", []) if t.get("task_id") == task_id), None)
            if task is None:
                return None, f"补拍任务 {task_id} 不存在"
            if task.get("status") == TASK_DONE:
                return None, "补拍任务已回传完整，相邻样瓶或多余影像都不能再占用"
            category = angle_category(photo.get("拍摄角度", ""))
            if category is None or category not in task.get("angles", []):
                return None, f"角度 {photo.get('拍摄角度') or '未知'} 不在本任务补拍范围 {task.get('angles')}"
            if category in task.get("delivered", {}):
                return None, f"角度 {category} 已回传，等待巡护签认"
            task.setdefault("delivered", {})[category] = photo_id
            task["status"] = TASK_DONE if all(a in task["delivered"] for a in task["angles"]) else TASK_PARTIAL
            store.link_ref("photo", photo_id, self.MODULE, form_id, "evidence_photo")
        return task, f"补拍影像已关联到 {bottle}（{task['status']}）"

    # ── 巡护签认 ──

    def endorse_photo(self, form_id: int, photo_id: int, patrol: str) -> tuple[dict[str, Any] | None, str]:
        """巡护员签认：本瓶影像签认后才可供审核。"""
        if not patrol.strip():
            return None, "缺少签认人"
        form = self.get_entry(form_id)
        if form is None:
            return None, f"样瓶证据单 {form_id} 不存在"
        photo = store.find("photo", photo_id)
        if photo is None:
            return None, f"影像 {photo_id} 不存在"
        if photo.get("样瓶编号") != form.get("样瓶编号"):
            return None, (
                f"影像 {photo.get('登记编号', photo_id)} 属于样瓶 "
                f"{photo.get('样瓶编号') or '未标注'}，只能签认 {form.get('样瓶编号')} 的影像"
            )
        rows = store.rows("photo")
        for row in rows:
            if row["id"] == photo_id:
                row["巡护签认"] = patrol.strip()
        store.update_rows("photo", rows)
        return store.find("photo", photo_id), f"影像已经巡护员 {patrol.strip()} 签认，可供审核"

    # ── 审核签阅与回执 ──

    def submit_review(self, form_id: int, photo_ids: list[int], reviewer: str) -> tuple[dict[str, Any] | None, str]:
        """审核员签阅影像并出具回执；初审之后的签阅一律记作补验。"""
        reviewer = reviewer.strip()
        if not reviewer:
            return None, "缺少签阅人"
        with store.edit(self.MODULE):
            form = self.get_entry(form_id)
            if form is None:
                return None, f"样瓶证据单 {form_id} 不存在"
            if form.get("status") == "已归档":
                return None, "证据单已归档，不能签阅"
            bottle = form.get("样瓶编号", "")
            signs = form.setdefault("signs", {})
            receipts = form.setdefault("receipts", [])
            photos: list[dict[str, Any]] = []
            for pid in photo_ids:
                photo = store.find("photo", pid)
                if photo is None:
                    return None, f"影像 {pid} 不存在"
                if photo.get("样瓶编号") != bottle:
                    return None, (
                        f"影像 {photo.get('登记编号', pid)} 属于样瓶 "
                        f"{photo.get('样瓶编号') or '未标注'}，不能并入 {bottle} 的审核"
                    )
                if not photo.get("巡护签认"):
                    return None, f"影像 {photo.get('登记编号', pid)} 未经巡护员签认，不可供审核"
                if str(pid) in signs:
                    return None, f"影像 {photo.get('登记编号', pid)} 已签阅，不能重复进入回执"
                photos.append(photo)
            if not photos:
                return None, "未选择需要签阅的影像"
            if receipts:
                kind, refs = "补验", receipts[0]["回执编号"]
            else:
                covered = {angle_category(p.get("拍摄角度", "")) for p in photos}
                missing = [c for c in REQUIRED_CATEGORIES if c not in covered]
                if missing:
                    return None, f"初审受理边界未达成：缺少 {'、'.join(missing)} 影像"
                kind, refs = "初审", ""
            receipt = {
                "回执编号": f"RC-{form_id:04d}-{len(receipts) + 1}",
                "类型": kind,
                "样瓶编号": bottle,
                "签阅照片": [p.get("登记编号", "") for p in photos],
                "签阅照片id": [p["id"] for p in photos],
                "签阅人": reviewer,
                "签阅时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "关联回执": refs,
            }
            receipts.append(receipt)
            for photo in photos:
                signs[str(photo["id"])] = {
                    "signed_by": reviewer,
                    "receipt": receipt["回执编号"],
                    "signed_at": receipt["签阅时间"],
                }
            rows = store.rows("photo")
            signed_ids = {p["id"] for p in photos}
            for row in rows:
                if row["id"] in signed_ids:
                    row["审核签阅"] = reviewer
                    row["签阅回执"] = receipt["回执编号"]
            store.update_rows("photo", rows)
            if kind == "初审":
                form["status"] = "已受理"
        return receipt, f"{kind}回执 {receipt['回执编号']} 已出具，签阅 {len(photos)} 张"
