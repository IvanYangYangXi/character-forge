import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/character-forge/scripts'))
import joint_review as ledger
import structure_review as audit

PALM = [[0,0,0],[10,0,0],[1,10,0],[0,0,7],[5,2,3]]
HAND = dict(kind="rigid", object="Arm", ids=list(range(5)), limits=dict(p95_mm=.5, peak_mm=1))


def rings():
    return np.array([[[2,0,z],[0,3,z],[-2,0,z],[0,-3,z]] for z in (2,6,9,12)], float)


class Geometry(unittest.TestCase):
    def test_axial_slide(self):
        a = rings()
        b = a.copy()
        b[1,:,2] -= 3
        self.assertAlmostEqual(audit.compare_limb(a,b)["center_shift_mm"], 3)

    def test_pivot_derived_without_self_report(self):
        ids = np.arange(5,21).reshape(4,4).tolist()
        arm = dict(kind="limb", object="Arm", ids=ids, limits=dict(length_change_pct=2,
                   width_change_pct=5, center_shift_mm=3, twist_step_deg=20))
        wrist = dict(kind="pivot", limb="arm", block="palm", limits=dict(separation_mm=2))
        checks = dict(arm=arm, palm=HAND, wrist=wrist)
        spec = dict(base_sha256="a"*64,checks=checks)
        a = dict(unit="mm_Zup", topology={"Arm":"a"*64}, model_sha256="b"*64,
                 selection=audit.selection(checks), samples=dict(arm=rings().tolist(),palm=PALM))
        b = copy.deepcopy(a)
        b["samples"]["palm"] = (np.array(PALM)+[60,0,0]).tolist()
        r = audit.assess(spec,a,b,"b"*64)
        self.assertEqual(r["failed"],["wrist.separation_mm"])
        b["samples"]["wrist"] = 0
        with self.assertRaises(ValueError):
            audit.assess(spec,a,b,"b"*64)

    def test_pivot_allows_rotation_rejects_detachment(self):
        c = dict(kind="pivot", limb="arm", block="palm", limits=dict(separation_mm=2))
        before = dict(arm=rings(), palm=PALM)
        center = np.array([0,0,12])
        rotated = (np.array(PALM)-center) @ [[1,0,0],[0,0,1],[0,-1,0]] + center
        after = dict(arm=rings(), palm=rotated)
        self.assertAlmostEqual(audit.pivot(c,before,after)["separation_mm"], 0)
        after["palm"] += [0,60,0]
        self.assertAlmostEqual(audit.pivot(c,before,after)["separation_mm"], 60)
        self.assertAlmostEqual(audit.measure(HAND,PALM,after["palm"])["peak_mm"],0)
        with self.assertRaises(ValueError):
            audit.validate(dict(base_sha256="0"*64, checks=dict(wrist=c,palm=HAND)))

    def test_limb_preserves_pose_but_detects_twist(self):
        base = rings()
        rotated = base @ [[1,0,0],[0,0,1],[0,-1,0]] + 6
        self.assertLess(max(audit.compare_limb(base, rotated).values()), 1e-8)
        rotated[1] = np.roll(rotated[1], 2, axis=0)
        self.assertAlmostEqual(audit.compare_limb(base, rotated)["twist_step_deg"], 180)

    def test_limb_rejects_kinks_and_collapse(self):
        base = rings()
        modified = base.copy()
        modified[2,:,0] *= .33
        modified[1,:,1] += 4
        val = audit.compare_limb(base, modified)
        self.assertGreater(val["width_change_pct"], 60)
        self.assertAlmostEqual(val["center_shift_mm"], 4)
        with self.assertRaises(ValueError):
            audit.compare_limb(base, modified[[0,2,1,3]])
        modified[1,:,1] = 0
        with self.assertRaises(ValueError):
            audit.compare_limb(base, modified)

    def test_hem_and_hanging_strands(self):
        ids = [1,4,6,8]
        orig = [[0,0,4],[0,0,3],[0,0,2],[0,0,1]]
        test = [[0,0,4],[0,0,2],[0,0,3],[0,0,-1]]
        m = audit.measure(dict(kind="free_span", ids=ids), orig, test)
        self.assertEqual(m['rise_mm'], 1)
        self.assertEqual(m['kink_deg'], 180)
        self.assertGreater(m['length_change_pct'], 100)
        m = audit.measure(dict(kind="hem", floor_z_mm=0, ids=ids), orig, test)
        self.assertEqual(m['penetration_mm'], 1)
        self.assertGreater(m['float_p95_mm'], 3)

    def test_contacts_no_silent_omissions(self):
        c = dict(kind="contacts", objects=["yoke","sleeve","belt"])
        a = [["belt","sleeve",0],["belt","yoke",0],["sleeve","yoke",0]]
        for bad in (a[:-1], a+[["yoke","belt",1]], a[:2]+[["sleeve","yoke",True]]):
            with self.assertRaises(ValueError):
                audit.measure(c, a, bad)
        b = copy.deepcopy(a)
        b[2][2] = 8
        self.assertEqual(audit.measure(c, a, b)['intersecting_pairs'], 1)

    def test_invalid_inputs(self):
        for ids in ([0,1,2,-1],[1,2,3,3],[1,2,3,True],[0,1,2]):
            with self.assertRaises(ValueError):
                audit.validate(dict(base_sha256="0"*64, checks={"hand":dict(HAND, ids=ids)}))
        with self.assertRaises(ValueError):
            audit.measure(HAND, PALM, np.full((5,3), np.nan))


class Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root / "review"
        camera = ledger.digest(self.file("camera", "locked"))
        checks = {"hand":HAND}
        self.sample = dict(unit='mm_Zup', selection=audit.selection(checks), topology={'Arm':'a'*64},
                           model_sha256="a"*64, samples=dict(hand=PALM))
        frozen = ledger.digest(self.file("base", self.sample))
        self.plan = dict(stage='anatomy', approved_views=False, lab_only=True, protocol_version=2,
                         structure=dict(base_sha256=frozen, checks=checks), camera_set=camera, rules={
                             'x':dict(limit=2, drift=.1, view='front', unit='px', source='observed'),
                             'y':dict(limit=2, drift=.1, view='side', unit='px', source='holdout', hard=True)})
        ledger.update(self.db,"init",self.file("plan",self.plan))
        self.assertEqual(self.check("first",None,1.8)["active"],"first")

    def file(self, name, value):
        f = self.root / name
        f.write_text(json.dumps(value), "utf8")
        return f

    def check(self, name, parent, error, points=PALM, side=2, stale=False, hands=True):
        files = {k:self.file(name+k,k).name for k in ledger.VIEWS+('ear_left','ear_right','white_model','measurements','model')}
        sample = dict(self.sample, samples=dict(hand=points))
        if not stale:
            sample["model_sha256"] = ledger.digest(self.root / files['model'])
        files.update(camera="camera", structure_base="base", structure_sample=self.file(name+"raw",sample).name)
        candidate = dict(version=name, parent=parent, camera_set=self.plan['camera_set'], evidence=files,
                         checks=dict(dict.fromkeys(ledger.CHECKS,True), hands=hands), errors=dict(x=error, y=side),
                         structure={"failed":[]})
        return ledger.update(self.db,"check",self.file(name,candidate))

    def test_better_projection_does_not_buy_shape_damage(self):
        pts = copy.deepcopy(PALM)
        pts[-1][2] += 7
        state = self.check("wrong","first",0,pts)
        self.assertEqual(state["active"], "first")
        self.assertIn("structure.hand.peak_mm",state["versions"]["wrong"]["decision"]["failed"])
        self.assertEqual(self.check("better","first",.7)["active"], "better")
        self.assertEqual(ledger.update(self.db, "rollback", "first")["active"], "first")
        with self.assertRaises(ValueError):
            ledger.update(self.db, "rollback", "wrong")

    def test_explicit_veto(self):
        state = self.check("broken","first",0,hands=False)
        self.assertEqual(state["active"],"first")
        self.assertIn("hands",state["versions"]["broken"]["decision"]["failed"])

    def test_hard_limit(self):
        state = self.check("wrong","first",0,side=2.05)
        self.assertEqual(state["active"], "first")
        self.assertIn("limit.y", state["versions"]["wrong"]["decision"]["failed"])

    def test_stale_evidence(self):
        with self.assertRaises(ValueError):
            self.check("wrong","first",0,stale=True)
        self.file("base", {"unrelated":True})
        with self.assertRaises(ValueError):
            self.check("changed","first",0)
        self.assertEqual(ledger.read(self.db/"ledger.json")["active"], "first")

    def test_fit_view_leak(self):
        self.plan["rules"]["y"]["view"] = "front"
        self.plan["rules"]["z"] = dict(self.plan["rules"]["y"],view="other")
        with self.assertRaises(ValueError):
            ledger.validate(self.plan)


if __name__ == "__main__":
    unittest.main()
