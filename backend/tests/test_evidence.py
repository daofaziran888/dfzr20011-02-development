"""样瓶取证业务测试：取证夹视图、补拍任务、巡护签认、审核回执与跨瓶防护。

场景主线（A07 办件）：
原审核员看完 B1 瓶签和 P1 全景提交审核，回执迟到；接班人从影像端交上同瓶当天拍的 P2，
两张现场照都经巡护员签认为可供审核，但 P2 尚未被审核员实际看过；
接班人从手机打开同一个 A07 办件签阅 P2 —— 应记作第一次回条之后的补验，
而不是并回同一次审核；A08 的照片不能为 A07 补够两张，也不能占用 A07 的凭据。
"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.store import store
from app.services.evidence_form import EvidenceFormService
from app.services.photo import PhotoService

# 种子数据：证据单 1=A07、2=A08；影像 6=A07-B1、7=A07-P1、8=A08-B1、9=A08-P1（均已巡护签认）
FORM_A07 = 1
PHOTO_A07_B1 = 6
PHOTO_A07_P1 = 7
PHOTO_A08_P1 = 9


class EvidenceTestCase(unittest.TestCase):
    """每个用例一份独立数据库，互不影响。"""

    def setUp(self):
        self._db_path = tempfile.mktemp(suffix=f"_{self._testMethodName}.sqlite3")
        Path(self._db_path).unlink(missing_ok=True)
        os.environ["WORKBENCH_DB"] = self._db_path
        import app.store as sm
        sm.store.path = Path(self._db_path)
        sm.store.__init__()
        self.svc = EvidenceFormService()
        self.photo_svc = PhotoService()

    def tearDown(self):
        Path(self._db_path).unlink(missing_ok=True)

    def make_photo(self, **overrides):
        """通过影像模块登记一张样瓶取证照片（默认 A07 当天 P2，未经巡护签认）。"""
        values = {
            "拍摄位置": "淠河中游大桥下", "拍摄时间": "2026-12-01",
            "图片描述": "补拍影像", "分类标签": "样瓶取证",
            "样瓶编号": "A07", "拍摄角度": "P2", "来源": "影像端",
            "登记编号": "PHOT-A07-P2", "负责人": "接班人乙",
            "生效版本": "v1.0", "备注说明": "",
        }
        values.update(overrides)
        entry, missing = self.photo_svc.create_entry(values)
        self.assertEqual(missing, [])
        return entry


class TestEvidenceFolder(EvidenceTestCase):
    """取证夹视图：已有照片、还需补拍的角度、每张是否经过审核"""

    def test_folder_lists_bottle_photos_with_review_flags(self):
        folder = self.svc.folder(FORM_A07)
        self.assertIsNotNone(folder)
        self.assertEqual(folder["form"]["样瓶编号"], "A07")
        codes = [p["登记编号"] for p in folder["photos"]]
        self.assertEqual(codes, ["PHOT-A07-B1", "PHOT-A07-P1"])
        for photo in folder["photos"]:
            self.assertTrue(photo["可供审核"])    # 巡护员已签认
            self.assertFalse(photo["已审核"])     # 尚未被审核员看过
        # A08 的照片不会混进 A07 的取证夹
        self.assertNotIn("PHOT-A08-B1", codes)
        self.assertNotIn("PHOT-A08-P1", codes)

    def test_folder_shows_missing_angles(self):
        # A07 已有瓶签＋采样点 → 无缺口
        self.assertEqual(self.svc.folder(FORM_A07)["missing_angles"], [])
        # 新开一瓶（无任何照片）→ 两类角度都缺
        entry, missing = self.svc.create_entry({
            "样瓶编号": "A09", "采样点": "龙子湖北岸", "采样日期": "2026-12-01",
            "需拍角度": "瓶签,采样点", "登记编号": "EVID-T001",
            "负责人": "李监测", "生效版本": "v1.0", "备注说明": "缺口测试",
        })
        self.assertEqual(missing, [])
        folder = self.svc.folder(entry["id"])
        self.assertEqual(folder["missing_angles"], ["瓶签", "采样点"])
        self.assertEqual(folder["outstanding_angles"], ["瓶签", "采样点"])

    def test_folder_missing_for_unknown_form(self):
        self.assertIsNone(self.svc.folder(999))


class TestReshootTasks(EvidenceTestCase):
    """补拍任务：从证据单领取、未回传完整可辨认、跨瓶与跨日防护"""

    def test_issue_reshoot_creates_task_and_dispatch(self):
        before = len(store.rows("dispatch"))
        task, msg = self.svc.issue_reshoot(FORM_A07, ["采样点"], "现场影像组")
        self.assertIsNotNone(task, msg)
        self.assertEqual(task["status"], "待回传")
        # 现场影像从任务派发领取补拍任务
        self.assertEqual(len(store.rows("dispatch")), before + 1)
        dispatch = store.rows("dispatch")[-1]
        self.assertIn("A07", dispatch["任务内容"])
        self.assertEqual(dispatch["指派人员"], "现场影像组")
        # 未回传的角度在取证夹中可辨认
        self.assertIn("采样点", self.svc.folder(FORM_A07)["outstanding_angles"])

    def test_issue_reshoot_rejects_unknown_angle(self):
        task, msg = self.svc.issue_reshoot(FORM_A07, ["特写"], "现场影像组")
        self.assertIsNone(task)
        self.assertIn("角度", msg)

    def test_deliver_rejects_other_bottle(self):
        """相邻样瓶不能占用这份任务：A08 的照片不能关联到 A07"""
        task, _ = self.svc.issue_reshoot(FORM_A07, ["采样点"], "现场影像组")
        result, msg = self.svc.deliver_reshoot(FORM_A07, task["task_id"], PHOTO_A08_P1)
        self.assertIsNone(result)
        self.assertIn("A08", msg)
        folder = self.svc.folder(FORM_A07)
        self.assertEqual(folder["reshoot_tasks"][0]["status"], "待回传")
        self.assertEqual(folder["reshoot_tasks"][0]["delivered"], {})

    def test_deliver_rejects_photo_from_another_day(self):
        task, _ = self.svc.issue_reshoot(FORM_A07, ["采样点"], "现场影像组")
        stale = self.make_photo(拍摄时间="2026-11-30", 登记编号="PHOT-A07-PX")
        result, msg = self.svc.deliver_reshoot(FORM_A07, task["task_id"], stale["id"])
        self.assertIsNone(result)
        self.assertIn("当天", msg)

    def test_partial_delivery_is_distinguishable(self):
        """补拍照尚未回传完整时要能辨认：部分回传"""
        task, _ = self.svc.issue_reshoot(FORM_A07, ["瓶签", "采样点"], "现场影像组")
        b2 = self.make_photo(拍摄角度="B2", 登记编号="PHOT-A07-B2")
        task, msg = self.svc.deliver_reshoot(FORM_A07, task["task_id"], b2["id"])
        self.assertIsNotNone(task, msg)
        self.assertEqual(task["status"], "部分回传")
        folder = self.svc.folder(FORM_A07)
        self.assertEqual(folder["reshoot_tasks"][0]["status"], "部分回传")
        self.assertIn("采样点", folder["outstanding_angles"])
        self.assertNotIn("瓶签", folder["outstanding_angles"])

    def test_deliver_rejects_unrequested_angle(self):
        task, _ = self.svc.issue_reshoot(FORM_A07, ["采样点"], "现场影像组")
        b2 = self.make_photo(拍摄角度="B2", 登记编号="PHOT-A07-B2")
        result, msg = self.svc.deliver_reshoot(FORM_A07, task["task_id"], b2["id"])
        self.assertIsNone(result)
        self.assertIn("范围", msg)

    def test_fulfilled_task_cannot_be_occupied(self):
        """已回传完整的任务不能再被占用"""
        task, _ = self.svc.issue_reshoot(FORM_A07, ["采样点"], "现场影像组")
        p2 = self.make_photo()
        task, msg = self.svc.deliver_reshoot(FORM_A07, task["task_id"], p2["id"])
        self.assertEqual(task["status"], "已回传")
        p3 = self.make_photo(拍摄角度="P3", 登记编号="PHOT-A07-P3")
        result, msg = self.svc.deliver_reshoot(FORM_A07, task["task_id"], p3["id"])
        self.assertIsNone(result)
        self.assertIn("已回传完整", msg)


class TestReviewFlow(EvidenceTestCase):
    """A07 办件全流程：送审回执迟到 × 影像端补拍交错 × 接班人补验"""

    def test_a07_interleaved_review_and_reshoot(self):
        svc = self.svc

        # ① 监测员打开取证夹：A07 已有 B1 瓶签、P1 全景，均未经审核
        folder = svc.folder(FORM_A07)
        self.assertEqual([p["拍摄角度"] for p in folder["photos"]], ["B1", "P1"])
        self.assertTrue(all(not p["已审核"] for p in folder["photos"]))

        # ② 证据单签发采样点补拍任务，现场影像领取（尚未回传，状态可辨认）
        task, msg = svc.issue_reshoot(FORM_A07, ["采样点"], "现场影像组")
        self.assertEqual(task["status"], "待回传")

        # ③ 原审核员看完 B1、P1 提交审核：
        #    已有两张合规照片即达自己的受理边界，不被待回传的补拍任务阻塞
        r1, msg = svc.submit_review(FORM_A07, [PHOTO_A07_B1, PHOTO_A07_P1], "审核员甲")
        self.assertIsNotNone(r1, msg)
        self.assertEqual(r1["类型"], "初审")
        self.assertEqual(r1["签阅照片"], ["PHOT-A07-B1", "PHOT-A07-P1"])
        self.assertEqual(r1["签阅人"], "审核员甲")
        self.assertEqual(svc.get_entry(FORM_A07)["status"], "已受理")
        r1_snapshot = copy.deepcopy(r1)

        # ④ 回执迟到期间，接班人从影像端交上同瓶当天拍的 P2，关联到 A07 的补拍任务（交错）
        p2 = self.make_photo()
        self.assertFalse(bool(p2.get("巡护签认")))
        task, msg = svc.deliver_reshoot(FORM_A07, task["task_id"], p2["id"])
        self.assertIsNotNone(task, msg)
        self.assertEqual(task["status"], "已回传")

        # ⑤ 巡护员签认 P2 可供审核 → 完成后的补拍进入同轮待核
        _, msg = svc.endorse_photo(FORM_A07, p2["id"], "赵巡护")
        folder = svc.folder(FORM_A07)
        self.assertIn(p2["id"], folder["pending_review"])
        # 但签阅前不能出现在已阅列表中
        self.assertNotIn(p2["id"], folder["viewed"])
        self.assertEqual(folder["viewed"], [PHOTO_A07_B1, PHOTO_A07_P1])

        # ⑥ 迟到的初审回执送达：仍只列实际签阅的 B1、P1 与签阅者
        receipts = svc.folder(FORM_A07)["receipts"]
        self.assertEqual(len(receipts), 1)
        self.assertEqual(receipts[0], r1_snapshot)

        # ⑦ 接班人从手机打开同一个 A07 办件，签阅未看过的 P2
        r2, msg = svc.submit_review(FORM_A07, [p2["id"]], "接班人乙")
        self.assertIsNotNone(r2, msg)
        # 核对结论：第一次回条已出具，P2 记作补验，而不是并回同一次审核
        self.assertEqual(r2["类型"], "补验")
        self.assertEqual(r2["关联回执"], r1["回执编号"])
        self.assertEqual(r2["签阅照片"], ["PHOT-A07-P2"])
        self.assertEqual(r2["签阅人"], "接班人乙")

        # ⑧ 既有已阅记录与初审回执不被抹掉、不被改写
        receipts = svc.folder(FORM_A07)["receipts"]
        self.assertEqual(len(receipts), 2)
        self.assertEqual(receipts[0], r1_snapshot)
        signs = svc.get_entry(FORM_A07)["signs"]
        self.assertEqual(signs[str(PHOTO_A07_B1)]["receipt"], r1["回执编号"])
        self.assertEqual(signs[str(PHOTO_A07_P1)]["receipt"], r1["回执编号"])
        self.assertEqual(signs[str(PHOTO_A07_B1)]["signed_by"], "审核员甲")

        # ⑨ 每张照片是否经过审核都显示出来：P2 已审核，待核清空
        folder = svc.folder(FORM_A07)
        flags = {p["拍摄角度"]: p["已审核"] for p in folder["photos"]}
        self.assertEqual(flags, {"B1": True, "P1": True, "P2": True})
        self.assertEqual(folder["pending_review"], [])
        p2_view = next(p for p in folder["photos"] if p["拍摄角度"] == "P2")
        self.assertEqual(p2_view["审核人"], "接班人乙")
        self.assertEqual(p2_view["签阅回执"], r2["回执编号"])

    def test_a08_photo_cannot_fill_a07_review(self):
        """A08 的照片不能为 A07 补够两张，也不能占用 A07 的凭据"""
        r, msg = self.svc.submit_review(FORM_A07, [PHOTO_A07_B1, PHOTO_A08_P1], "审核员甲")
        self.assertIsNone(r)
        self.assertIn("A08", msg)
        self.assertEqual(self.svc.folder(FORM_A07)["receipts"], [])
        self.assertEqual(self.svc.folder(FORM_A07)["viewed"], [])

    def test_initial_review_requires_same_bottle_categories(self):
        """只有瓶签、缺同瓶采样点 → 未达初审受理边界"""
        r, msg = self.svc.submit_review(FORM_A07, [PHOTO_A07_B1], "审核员甲")
        self.assertIsNone(r)
        self.assertIn("采样点", msg)
        self.assertEqual(self.svc.folder(FORM_A07)["receipts"], [])

    def test_unendorsed_photo_cannot_be_reviewed(self):
        """未经巡护员签认的照片不可供审核"""
        p2 = self.make_photo()
        r, msg = self.svc.submit_review(FORM_A07, [PHOTO_A07_B1, PHOTO_A07_P1, p2["id"]], "审核员甲")
        self.assertIsNone(r)
        self.assertIn("签认", msg)
        self.assertEqual(self.svc.folder(FORM_A07)["receipts"], [])

    def test_duplicate_sign_rejected(self):
        """已签阅的照片不能重复进入回执"""
        r1, _ = self.svc.submit_review(FORM_A07, [PHOTO_A07_B1, PHOTO_A07_P1], "审核员甲")
        self.assertIsNotNone(r1)
        r2, msg = self.svc.submit_review(FORM_A07, [PHOTO_A07_B1], "接班人乙")
        self.assertIsNone(r2)
        self.assertIn("已签阅", msg)
        self.assertEqual(len(self.svc.folder(FORM_A07)["receipts"]), 1)

    def test_cross_bottle_endorse_rejected(self):
        """巡护员只能签认本证据单样瓶的影像"""
        photo, msg = self.svc.endorse_photo(FORM_A07, PHOTO_A08_P1, "赵巡护")
        self.assertIsNone(photo)
        self.assertIn("A08", msg)

    def test_review_requires_reviewer(self):
        r, msg = self.svc.submit_review(FORM_A07, [PHOTO_A07_B1, PHOTO_A07_P1], " ")
        self.assertIsNone(r)
        self.assertIn("签阅人", msg)


if __name__ == "__main__":
    unittest.main()
