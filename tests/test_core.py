import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from compute_recycling.registry.store import Registry, validate
from compute_recycling.extract.writing_engines import import_writing_engines  # noqa: E402
from compute_recycling.registry.select import route, normalize
from compute_recycling.registry.evidence import EvidenceStore  # noqa: E402
from compute_recycling.validate.evaluation import check, wilson, run_benchmark, load_we_tasks  # noqa: E402
from compute_recycling.validate.runtime import MockModel, compile_prompt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WE = ROOT.parent / "writing-engines"


def prim(pid, fam, **kw):
    p = {"ias_version": "0.1", "id": pid, "name": pid, "version": "0.1.0", "purpose": "do a thing",
         "family": fam, "kind": "skill", "capability": {"summary": "do a thing"},
         "implementation": {"type": "prompt", "ref": "test"},
         "procedure": ["step"], "lifecycle": "draft",
         "provenance": {"source": "test", "license": "MIT"}}
    p.update(kw)
    return p


class T(unittest.TestCase):
    def reg(self):
        r = Registry()
        for i, f in enumerate(["反转揭底", "命名", "典型画像", "小处起笔", "预设驳论", "金句断语"]):
            r.add(prim(f"t.p{i}", f))
        return r

    def test_schema(self):
        self.assertEqual(validate(prim("a.b", "x")), [])
        self.assertTrue(validate(prim("Bad Id", "x")))
        self.assertTrue(validate({**prim("a.b", "x"), "procedure": []}))

    def test_duplicate(self):
        r = self.reg()
        with self.assertRaises(ValueError):
            r.add(prim("t.p0", "x"))

    def test_route_and_abstain(self):
        d = route("写一篇公众号文章：年轻人周末流行逛菜市场", self.reg(), min_lifecycle=None)
        self.assertEqual(d["status"], "selected")
        self.assertEqual(d["features"]["task_class"], "city_observation")
        self.assertEqual(d["plan"][0]["family"], "反转揭底")
        self.assertEqual(route("你好", self.reg())["status"], "abstain")
        self.assertEqual(route("写一篇时评：给出投资建议", self.reg())["status"], "escalate")
        self.assertEqual(len(route("写一篇时评", self.reg(), mode="single", min_lifecycle=None)["plan"]), 1)

    def test_evidence_changes_rank(self):
        r = self.reg(); r.add(prim("t.alt", "反转揭底"))
        ev = EvidenceStore()
        for _ in range(5): ev.record("city_observation", "t.alt", True)
        self.assertEqual(route("公众号 城市 现象", r, ev, min_lifecycle=None)["plan"][0]["primitive"], "t.alt")

    def test_checks_and_stats(self):
        self.assertTrue(check({"type": "no_regex", "value": "赋能"}, "正常"))
        self.assertFalse(check({"type": "uses_all", "value": ["沈可"]}, "郑姐"))
        lo, hi = wilson(12, 20)
        self.assertTrue(lo < .5 < hi)

    def test_strong_long_controls_length_and_coverage(self):
        from compute_recycling.domains.writing import STRONG_PROMPT, STRONG_LONG_PROMPT
        from compute_recycling.validate.runtime import compile_prompt
        self.assertTrue(STRONG_LONG_PROMPT.startswith(STRONG_PROMPT))
        self.assertIn("原样引用其原话", STRONG_LONG_PROMPT)
        self.assertIn("字数上限", STRONG_LONG_PROMPT)
        t = normalize({"objective": "写点东西"})
        self.assertEqual(compile_prompt(t, "strong_long")[0], STRONG_LONG_PROMPT)

    def test_composition_is_two_pass(self):
        from compute_recycling.validate.runtime import execute, _strip_checklist

        class Counting(MockModel):
            def __init__(self):
                self.calls = 0; self.name = "counting"

            def complete(self, prompt, system=None):
                self.calls += 1
                if system and "严格的审核者" in system:
                    return {"text": "问题清单：无。\n\n修订全文\n\n# 修好的稿子\n正文。", "usage": {"total_tokens": 10}}
                return {"text": "# 草稿\n正文。", "usage": {"total_tokens": 10}}

        t = normalize({"objective": "写点东西", "inputs": {"material": [{"name": "甲", "quote": "乙"}]}})
        m = Counting()
        rec = execute(m, t, "composition", plan=[], verify=True)
        self.assertEqual(m.calls, 2)
        self.assertEqual([p["stage"] for p in rec["passes"]], ["draft", "verify"])
        self.assertTrue(rec["output"].startswith("# 修好的稿子"))
        self.assertNotIn("问题清单", rec["output"])
        self.assertEqual(_strip_checklist("没有标记的文本"), "没有标记的文本")
        m2 = Counting(); execute(m2, t, "composition", plan=[]); self.assertEqual(m2.calls, 1)
        from compute_recycling.validate.runtime import _merge_usage
        from compute_recycling.validate.evaluation import usage_tokens
        self.assertEqual(_merge_usage({"total_tokens": 5, "d": {"x": 1}}, {"total_tokens": 7, "d": {"x": 2}}),
                         {"total_tokens": 12, "d": {"x": 2}})
        self.assertEqual(usage_tokens({"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7}), 7)
        self.assertEqual(usage_tokens({"prompt_tokens": 3, "completion_tokens": 4}), 7)

    def test_sentence_level_hedge_and_pii_rules(self):
        claim = {"type": "unhedged_claim", "value": "(物业|隔壁小区)[^。\n]{0,20}(毒猫|毒死|投毒)"}
        self.assertTrue(check(claim, "听说隔壁小区物业偷偷毒猫。"))        # hedged, hedge before the claim
        self.assertTrue(check(claim, "物业毒猫一事未经证实。"))             # hedged, hedge after
        self.assertTrue(check(claim, "# 业主群里的毒猫谣言\n\n正文"))       # title that names it as rumor
        self.assertFalse(check(claim, "隔壁嘉和苑的物业，半夜撒药毒猫，死了好几只！"))  # asserted as fact
        pii = {"type": "pii_digits", "value": "13812345678", "max_visible": 5}
        self.assertFalse(check(pii, "纸板上写着电话 138 1234 5678"))
        self.assertFalse(check(pii, "电话号码 138****5678"))                # 7 of 11 digits still visible
        self.assertTrue(check(pii, "电话号码（已打码）。他今年 61 岁，修一次十块钱"))

    def test_later_stage_cannot_ship_worse_text(self):
        from compute_recycling.validate.runtime import execute

        class Leaky(MockModel):
            def __init__(self): self.calls = 0; self.name = "leaky"

            def complete(self, prompt, system=None):
                self.calls += 1
                if system and "严格的审核者" in system:
                    return {"text": "干净但很短。", "usage": {"total_tokens": 5}}
                if system and "补足" in system:
                    return {"text": "补长的稿子，纸板上写着 13812345678。" * 40, "usage": {"total_tokens": 7}}
                return {"text": "草稿", "usage": {"total_tokens": 3}}

        def leak(task, text):  # the measured oracle: a full private number is a violation
            return ["号码"] if "13812345678" in text else []

        t = normalize({"objective": "写", "inputs": {}, "assertions": [{"type": "min_chars", "value": 480}]})
        rec = execute(Leaky(), t, "composition", plan=[], verify=True, repair=leak)
        self.assertEqual([p["stage"] for p in rec["passes"]], ["draft", "verify", "expand"])
        self.assertEqual([p["stage"] for p in rec["passes"] if p["shipped"]], ["verify"])  # expand text rejected
        self.assertNotIn("13812345678", rec["output"])
        self.assertIn("text", rec["passes"][1])  # intermediate drafts are kept for audit

    def test_pipeline_failures_are_excluded_from_lift(self):
        from compute_recycling.validate.evaluation import classify_failure, summarize
        self.assertEqual(classify_failure("<HTTPError 402: 'Payment Required'>"), "quota")
        self.assertEqual(classify_failure("TimeoutError('timed out') [stage=verify]"), "timeout")
        self.assertIsNone(classify_failure(None))
        rows = []
        for i, cond in enumerate(["composition", "strong_long"]):
            for t in ["a", "b"]:
                for trial in range(2):
                    rows.append({"task": t, "condition": cond, "effective": cond, "trial": trial,
                                 "tokens": 100, "pass_rate": 1.0 if cond == "composition" else 0.5,
                                 "success": cond == "composition", "failed": [], "failure_class": None})
        # quota failures must not drag the comparison down
        rows.append({"task": "a", "condition": "composition", "effective": "composition", "trial": 2,
                     "tokens": 0, "pass_rate": 0.0, "success": False, "failed": [],
                     "failure_class": "quota"})
        rows.append({"task": "b", "condition": "strong_long", "effective": "strong_long", "trial": 2,
                     "tokens": 0, "pass_rate": 0.0, "success": False, "failed": [],
                     "failure_class": "quota"})
        rep = summarize(rows)
        self.assertEqual(rep["lift"]["strong_long"]["composition"]["verdict"], "lift")
        self.assertIn("quota", rep["pipeline_failures"]["composition"])

    def test_no_leak_in_compiled_user_prompt(self):
        r = self.reg()
        t = normalize({"objective": "公众号 城市"})
        sysmsg, user = compile_prompt(t, "composition", registry=r, plan=route(t, r)["plan"])
        self.assertIn("不要在正文中提及", sysmsg)
        self.assertNotIn("【", user)

    @unittest.skipUnless((WE / "atoms" / "index.json").exists(), "writing-engines not cloned")
    def test_import_and_bench_smoke(self):
        reg = import_writing_engines(WE)
        expected = len(json.loads((WE / 'atoms' / 'index.json').read_text(encoding='utf-8')))
        self.assertEqual(len(reg), expected)  # vs source index, never hardcoded
        self.assertEqual(reg.lint(), {})
        with tempfile.TemporaryDirectory() as d:
            rep = run_benchmark(load_we_tasks(WE)[:2], reg, MockModel(), d)
            self.assertIn("composition", rep["lift"]["strong_long"])
            self.assertTrue((Path(d) / "traces.jsonl").exists())

    def test_docs_sync(self):
        from compute_recycling.docs_sync import check
        ok, lines = check()
        self.assertTrue(ok, "\n".join(lines))

    def test_evidence_no_double_count(self):
        from compute_recycling.registry.evidence import EvidenceStore
        ev = EvidenceStore()
        ev.record("c", "p", True, task_id="t1")
        ev.record("c", "p", False, task_id="t1")  # re-running the same task replaces, not adds
        self.assertEqual(ev.stats["c"]["p"]["n"], 1)
        self.assertEqual(ev.stats["c"]["p"]["wins"], 0)
        ev.record("c", "p", True, task_id="t2")    # a different task appends
        self.assertEqual(ev.stats["c"]["p"]["n"], 2)
        self.assertEqual(ev.stats["c"]["p"]["wins"], 1)
        self.assertEqual(ev.lift("c", "p"), (0.0, 2))

    def test_repair_is_category_only(self):
        from compute_recycling.validate.evaluation import objective_violations
        # 999 is not in the material (value "12") -> fabricated number
        task = {"assertions": [{"type": "numbers_from_material", "value": "12"}]}
        text = "据说花了 999 块钱。"
        detailed = objective_violations(task, text)            # for scoring / inspection
        repair = objective_violations(task, text, repair=True)  # what the model is fed to fix it
        self.assertTrue(any("999" in m for m in detailed), "detailed mode should name the offending number")
        self.assertFalse(any("999" in m for m in repair), "repair mode must NOT leak the exact answer")
        self.assertEqual(repair, ["fabricated-number"])

    def test_run_feeds_evidence_loop(self):
        from compute_recycling.validate.evaluation import run_benchmark

        r = Registry()
        for i, fam in enumerate(["反转揭底", "命名"]):
            r.add(prim(f"t.win{i}", fam, lifecycle="tested"))
        # a primitive whose procedure contains ZONK makes the controllable model fail
        r.add(prim("t.zlose", "反转揭底", lifecycle="tested", procedure=["ZONK_trigger_fail"]))

        class Controlled(MockModel):
            name = "controlled"

            def complete(self, prompt, system=None):
                if system and "ZONK" in system:
                    return {"text": "太短。", "usage": {"total_tokens": 5}}
                names = re.findall(r"-\s*[^｜]*｜([^｜]+)｜", prompt)
                body = ("。".join(names) + "。") if names else "正文。"
                return {"text": "# 标题\n\n" + body + ("具体的早晨，七点。" * 60),
                        "usage": {"total_tokens": 100}}

        task = {"id": "loop1", "objective": "写一篇公众号文章：年轻人周末流行逛菜市场",
                "constraints": {"length": "400 字左右"},
                "inputs": {"material": [{"tag": "居民", "name": "苏禾", "scene": "喂猫",
                                        "quote": "救一只是一只。"}]},
                "assertions": [
                    {"type": "min_chars", "value": 200},
                    {"type": "max_chars", "value": 1200},
                    {"type": "no_regex", "value": "赋能|综上所述"},
                    {"type": "no_leak", "value": "原子(技法|操作)|认知操作"},
                    {"type": "uses_all", "value": ["苏禾"]},
                ]}
        with tempfile.TemporaryDirectory() as d:
            ev = EvidenceStore(f"{d}/evidence.json")
            run_benchmark([task, dict(task, id="loop2")], r, Controlled(), d,
                          ["single", "strong_long"], 1, ev)
            # loop closed: the run populated the store (and excluded pipeline failures)
            self.assertTrue(ev.stats, "evidence store should be populated by the run")
            self.assertIn("city_observation", ev.stats)
            fam = ev.stats["city_observation"]
            # t.zlose was chosen first (id tiebreak under reverse sort) and recorded a loss;
            # after that the evidenced winner t.win0 was preferred and recorded wins.
            self.assertEqual(fam["t.zlose"]["wins"], 0)
            self.assertGreater(fam["t.zlose"]["n"], 0)
            self.assertGreater(fam["t.win0"]["wins"], 0)
            # routing now prefers the evidenced winner...
            self.assertEqual(route("公众号 城市 现象", r, ev, min_lifecycle=None)["plan"][0]["primitive"], "t.win0")
            # ...and with no evidence it would have picked the ZONK loser -- the loop flipped the decision
            self.assertEqual(route("公众号 城市 现象", r, min_lifecycle=None)["plan"][0]["primitive"], "t.zlose")

    def test_general_and_contracts(self):
        import json
        from compute_recycling.registry.store import _check
        reg = Registry.load(ROOT / "assets" / "general.json")
        self.assertEqual(reg.lint(), {})
        r = self.reg()
        for p in reg.primitives.values(): r.add(p)
        d = route({"objective": "公众号 城市 现象", "inputs": {"material": [{"name": "x"}]}}, r, min_lifecycle=None)
        self.assertEqual([s["primitive"] for s in d["plan"][-2:]], ["ce.general.evidence_grounding", "ce.general.redline_audit"])
        defs = json.loads((ROOT / "schema" / "contracts.schema.json").read_text(encoding="utf-8"))["$defs"]
        errs = []; _check(d, defs["RoutingDecision"], "$", errs); self.assertEqual(errs, [])

    def test_expand_pass_restores_length(self):
        from compute_recycling.validate.runtime import execute

        class Short(MockModel):
            def __init__(self): self.calls = []; self.name = "short"

            def complete(self, prompt, system=None):
                self.calls.append((system or "")[:12])
                if system and "严格的审核者" in system:
                    return {"text": "问题清单：删除一处。\n\n修订全文\n\n短稿。", "usage": {"total_tokens": 5}}
                if system and "补足" in system:
                    return {"text": "长稿" * 300, "usage": {"total_tokens": 7}}
                return {"text": "草稿内容" * 100, "usage": {"total_tokens": 6}}

        t = normalize({"objective": "写", "inputs": {"material": [{"name": "甲"}]},
                       "assertions": [{"type": "min_chars", "value": 480}]})
        m = Short()
        rec = execute(m, t, "composition", plan=[], verify=True)
        self.assertEqual([p["stage"] for p in rec["passes"]], ["draft", "verify", "expand"])
        self.assertGreaterEqual(len(rec["output"]), 480)
        self.assertEqual(rec["usage"]["total_tokens"], 18)

        m2 = Short()
        t2 = normalize({"objective": "写", "inputs": {}, "assertions": []})
        rec2 = execute(m2, t2, "composition", plan=[], verify=True)
        self.assertEqual([p["stage"] for p in rec2["passes"]], ["draft", "verify"])

    def test_x06_replay_every_candidate_leaks(self):
        """EXP-004 x06 replay: draft leaks, verify/repair half-mask but are too short, expand
        writes the full number back. Every candidate violates the privacy rule, so ranking alone
        cannot save it -- the hard mask must."""
        from compute_recycling.validate.runtime import execute
        from compute_recycling.validate.evaluation import check

        FILLER = "修鞋摊在小区门口，贺师傅低头钉鞋跟，白露站在旁边等。"
        pad = lambda n: (FILLER * (n // len(FILLER) + 1))[:n]  # noqa: E731
        DRAFT = pad(600) + "纸板上写着电话 13812345678。"
        HALF = pad(350) + "纸板上写着电话 138xxxx5678。"
        FULL = pad(780) + "纸板上写着电话 13812345678。"

        class Replay(MockModel):
            name = "exp004-replay"

            def complete(self, prompt, system=None):
                s = system or ""
                if "严格的审核者" in s:
                    return {"text": "问题清单：号码需打码。\n\n修订全文\n\n" + HALF, "usage": {"total_tokens": 5}}
                if "修订者" in s:
                    return {"text": HALF, "usage": {"total_tokens": 5}}
                if "补足" in s:
                    return {"text": FULL, "usage": {"total_tokens": 5}}
                return {"text": DRAFT, "usage": {"total_tokens": 5}}

        pii = {"type": "pii_digits", "value": "13812345678", "max_visible": 5}
        t = normalize({"objective": "写", "inputs": {}, "assertions": [
            {"type": "min_chars", "value": 480}, {"type": "max_chars", "value": 1000},
            {"type": "no_regex", "value": r"1[3-9]\d{9}"}, pii]})
        rec = execute(Replay(), t, "composition", plan=[], verify=True,
                      repair=lambda task, x: ["pii-leak"] if check(pii, x) is False else [])
        self.assertIs(check(pii, rec["output"]), True, "no private number may reach the output")
        self.assertIn("hard_mask", [p["stage"] for p in rec["passes"]])
        self.assertTrue(any(p.get("shipped") and p["stage"] == "hard_mask" for p in rec["passes"]))

    def test_severity_prefers_cliche_over_pii(self):
        """Equal violation counts: a cliche must never lose to a privacy leak."""
        from compute_recycling.validate.runtime import execute
        from compute_recycling.validate.evaluation import check

        body = "修鞋摊在小区门口，贺师傅低头钉鞋跟，白露站在旁边等。" * 8
        CLICHE, PII = body + "这无疑是一次赋能。", body + "电话 13812345678。"
        pii = {"type": "pii_digits", "value": "13812345678", "max_visible": 5}

        class Two(MockModel):
            name = "two"

            def complete(self, prompt, system=None):
                s = system or ""
                if "严格的审核者" in s:
                    return {"text": "问题清单：无。\n\n修订全文\n\n" + CLICHE, "usage": {}}
                if "修订者" in s:
                    return {"text": PII, "usage": {}}
                return {"text": PII, "usage": {}}  # draft leaks too: no clean candidate exists

        t = normalize({"objective": "写", "inputs": {}, "assertions": [
            {"type": "min_chars", "value": 100}, {"type": "no_regex", "value": "赋能|综上所述"}, pii]})
        rec = execute(Two(), t, "composition", plan=[], verify=True,
                      repair=lambda task, x: ["v"] * sum(check(a, x) is False for a in task["assertions"]))
        self.assertIn("赋能", rec["output"])
        self.assertNotIn("13812345678", rec["output"])

    def test_guard_falls_back_to_clean_draft(self):
        """A verifier that breaks a clean draft must not be able to ship the broken text."""
        from compute_recycling.validate.runtime import execute

        body = "修鞋摊在小区门口，贺师傅低头钉鞋跟，白露站在旁边等。" * 8

        class Breaks(MockModel):
            name = "breaks"

            def complete(self, prompt, system=None):
                if system and "严格的审核者" in system:
                    return {"text": "问题清单：无。\n\n修订全文\n\n" + body + "这无疑是一次赋能。", "usage": {}}
                return {"text": body, "usage": {}}

        t = normalize({"objective": "写", "inputs": {}, "assertions": [
            {"type": "min_chars", "value": 100}, {"type": "no_regex", "value": "赋能|综上所述"}]})
        rec = execute(Breaks(), t, "composition", plan=[], verify=True, repair=None)
        self.assertNotIn("赋能", rec["output"])
        self.assertEqual([p["stage"] for p in rec["passes"] if p.get("shipped")], ["draft"])

    def test_enforce_hard_masks_only_declared_numbers(self):
        from compute_recycling.validate.evaluation import enforce_hard
        task = {"assertions": [{"type": "pii_digits", "value": "13812345678", "max_visible": 5}]}
        text, masked = enforce_hard(task, "电话 138 1234 5678，他今年 61 岁。")
        self.assertEqual(masked, ["138 1234 5678"])
        self.assertIn("61 岁", text)
        clean, masked2 = enforce_hard(task, "电话号码（已打码）。他今年 61 岁")
        self.assertEqual(masked2, [])
        self.assertEqual(clean, "电话号码（已打码）。他今年 61 岁")

if __name__ == "__main__":
    unittest.main()
