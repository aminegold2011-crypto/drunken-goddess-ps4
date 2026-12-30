#!/usr/bin/env python3
"""Unittest suite for p17 agent-7 exe closure slice (U10/U4/U7/U6).

Checks the generated closure manifest against the verified exe contracts and
re-runs the shipping-exe probe in `--check` mode (byte-exact regeneration plus
271 exe-derived checks):

  analysis/gameplay/p17_agent7_exe_closure.json

Run from the repository root:
  python -m unittest tests.gameplay.test_p17_agent7_exe_closure -v
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "analysis/gameplay/p17_agent7_exe_closure.json"
PROBE_PATH = ROOT / "tools/gameplay/p17_agent7_exe_closure_probe.py"

EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DOSSIER_SHA256 = "c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class P17Agent7ExeClosureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load(MANIFEST_PATH)
        cls.closure = cls.manifest["closure"]
        cls.u10 = cls.closure["U10_finish_execute"]
        cls.u4 = cls.closure["U4_famdefeatsealed_target"]
        cls.u7 = cls.closure["U7_condition_accessor_identity"]
        cls.u6 = cls.closure["U6_ctor_defaults"]

    def test_manifest_scope_and_source(self):
        m = self.manifest
        self.assertEqual(m["schema"], "p17_agent7_exe_closure/v1")
        self.assertEqual(m["task"], "p17")
        self.assertEqual(m["agent"], 7)
        self.assertEqual(m["source_exe"]["size"], EXE_SIZE)
        self.assertEqual(m["source_exe"]["sha256"], EXE_SHA256)
        self.assertEqual(m["source_dossier"]["sha256"], DOSSIER_SHA256)
        self.assertEqual(m["verification"]["failures"], 0)
        self.assertGreaterEqual(m["verification"]["checks"], 271)
        self.assertEqual(m["builder"], "tools/gameplay/p17_agent7_exe_closure_probe.py")
        self.assertEqual(set(m["closure"]), {
            "U10_finish_execute", "U4_famdefeatsealed_target",
            "U7_condition_accessor_identity", "U6_ctor_defaults",
        })

    def test_manifest_sha256_matches_file(self):
        digest = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
        self.assertEqual(digest, "2195734f5fe8d0e3d003f9c58d66e35dbf48628702ad060c7716252f63ef4c86")

    def test_u10_native_table(self):
        table = self.u10["native_table"]
        self.assertEqual(table["va"], "0x147562800")
        self.assertEqual(len(table["entries"]), 10)
        self.assertEqual(table["lookup"], {
            "BuildDetailsTitle": "0x144480f80",
            "Execute": "0x144481480",
            "FinishAfterSeconds": "0x144481740",
            "FinishExecute": "0x1444817c0",
            "FinishOnNextTick": "0x1444817e0",
            "GetContextAs": "0x144481900",
            "GetDebugLabel": "0x144481ac0",
            "GetDetailsChipColor": "0x144481b80",
            "GetInstance": "0x144481c30",
            "RunSectionThenFinish": "0x144483850",
        })
        names = [e["name"] for e in table["entries"]]
        self.assertEqual(names, list(table["lookup"].keys()))

    def test_u10_finish_execute_thunk_and_body(self):
        fns = self.u10["functions"]
        thunk = fns["FinishExecute_thunk"]
        self.assertEqual(thunk["va"], "0x1444817c0")
        self.assertEqual(thunk["bytes"], 26)
        self.assertEqual(thunk["tail_target"], "0x144486980")
        self.assertEqual(thunk["fields"], ["0x20"])
        self.assertEqual(thunk["instructions"], [
            "mov rax, qword ptr [rdx + 0x20]",
            "xor r8d, r8d",
            "test rax, rax",
            "setne r8b",
            "add r8, rax",
            "mov qword ptr [rdx + 0x20], r8",
            "jmp 0x144486980",
        ])

        body = fns["FinishExecute_body"]
        self.assertEqual(body["va"], "0x144486980")
        self.assertEqual(body["pdata_chunks"], [["0x144486980", "0x1444869eb"]])
        self.assertEqual(body["pdata_span_bytes"], 107)
        self.assertEqual(body["calls"], ["0x141504aa0"])
        self.assertEqual(body["fields"],
                         ["0x40", "0x44", "0x4c", "0xc8", "0x110", "0x114", "0x118"])
        self.assertEqual(body["unconditional_jmps"], ["0x14448a680"])
        self.assertIn("cmp byte ptr [rcx + 0x4c], 0", body["instructions"])
        self.assertIn("mov byte ptr [rbx + 0x4c], 1", body["instructions"])

    def test_u10_finish_engine_and_hooks(self):
        fns = self.u10["functions"]
        engine = fns["finish_engine_0x14448a680"]
        self.assertEqual(engine["pdata_chunks"], [["0x14448a680", "0x14448a78a"]])
        self.assertEqual(engine["calls"], [
            "0x141402360", "0x14448a1d0", "0x144488b70", "0x1414d0a20"])
        self.assertEqual(engine["fields"],
                         ["0xc", "0xc8", "0x110", "0x114", "0x118", "0x128", "0x131"])
        self.assertEqual(engine["rip_refs"], ["0x14891bb00", "0x14891bb08"])

        post = fns["post_exec_0x14448a1d0"]
        self.assertEqual(post["pdata_span_bytes"], 282)
        self.assertEqual(post["calls"], [
            "0x141402360", "0x144486310", "0x144489b50", "0x1414d0a20", "0x144488c50"])

        pump = fns["resume_pump_0x144488b70"]
        self.assertEqual(pump["pdata_span_bytes"], 210)
        self.assertEqual(pump["calls"], ["0x141402360", "0x14448b2d0", "0x1414d0a20"])

        zero = fns["FinishOnNextTick_zero_delay"]
        self.assertEqual(zero["instructions"], ["xorps xmm1, xmm1", "jmp 0x144486710"])

        hook = fns["bcs_finish_hook_0x144d56700"]
        self.assertEqual(hook["fields"], ["0x90"])
        self.assertEqual(hook["calls"], ["0x144d56560"])
        self.assertEqual(hook["unconditional_jmps"], ["0x144d56560", "0x144486980"])

        contract = self.u10["contract"]
        self.assertEqual(contract["entry"], "0x1444817c0")
        self.assertEqual(contract["body"], "0x144486980")
        self.assertEqual(contract["engine"], "0x14448a680")

    def test_u4_famdefeatsealed_chain(self):
        self.assertEqual(self.u4["status"], "resolved_chain_semantic_names_open")
        evaluate = self.u4["functions"]["evaluate_0x144d914a0"]
        self.assertEqual(evaluate["tail_target"], "0x144d9cac0")
        self.assertEqual(evaluate["instruction_count"], 1)

        target = self.u4["functions"]["target_0x144d9cac0"]
        self.assertEqual(target["pdata_chunks"], [["0x144d9cac0", "0x144d9cb13"]])
        self.assertEqual(target["calls"],
                         ["indirect:qword ptr [rax + 0x170]", "0x144d49b10"])
        self.assertEqual(target["fields"], ["0xb8", "0x121", "0x170", "0x340"])
        self.assertEqual(target["instruction_count"], 25)

        resolver = self.u4["functions"]["subsystem_resolver_0x144d49b10"]
        self.assertEqual(resolver["calls"], ["0x144d01be0", "0x14141a2a0", "0x144d01be0"])
        self.assertEqual(resolver["tail_target"], "0x142f072e0")
        self.assertEqual(resolver["fields"], ["0x30", "0x38", "0x9e8"])

        getter = self.u4["class_getter"]
        self.assertEqual(getter["class_name"], "BCS_MainGameSubsystem")
        self.assertEqual(getter["class_size"], "0x6c8")
        self.assertEqual(getter["ctor_wrapper"], "0x144d0f260")
        self.assertEqual(getter["name_string_va"], "0x147915e60")

    def test_u7_accessor_graph(self):
        self.assertEqual(self.u7["status"], "resolved_accessor_graph_target_classes_open")
        graph = self.u7["accessor_graph"]
        self.assertEqual(graph["cmd_accessor"]["jmptarget"], "0x144d616a0")
        self.assertEqual(graph["condition_accessor"]["jmptarget"], "0x144d61720")
        self.assertEqual(graph["weak_target_resolvers"], {
            "0x1e0": "0x144d56ca0",
            "0x1e8": "0x144d56dc0",
            "0x1f8": "0x144d56d30",
        })
        ctx = self.u7["context_class"]
        self.assertEqual(ctx["name"], "BCS_ChobiContext")
        self.assertEqual(ctx["class_size"], "0x200")
        self.assertEqual(ctx["vtable"], "0x1478b5348")
        self.assertEqual(ctx["secondary_vtable"], "0x1478b5bd0")

        fns = self.u7["functions"]
        self.assertEqual(fns["cmd_root_accessor_0x144d56740"]["tail_target"], "0x144d616a0")
        self.assertEqual(fns["condition_accessor_0x144d56780"]["tail_target"], "0x144d61720")
        self.assertEqual(fns["typed_a_0x144d56c10"]["fields"], ["0xc", "0x5d", "0xb8"])
        self.assertEqual(fns["typed_a_0x144d56cb0"]["fields"], ["0xc", "0x5d", "0xb0"])
        self.assertEqual(fns["typed_b_0x144d56d40"]["fields"], ["0xc", "0x5d", "0x60"])
        self.assertIn("indirect:qword ptr [rdx + 0x2e8]",
                      fns["typed_b_vtable2e8_0x144d56ae0"]["calls"])
        self.assertEqual(fns["typed_b_vtable2e8_0x144d56ae0"]["calls"].count("0x141504aa0"), 4)

    def test_u7_condition_evaluates(self):
        expected = {
            "BCS_ChobiCondition_BarDrinkUsed": ("0x144d90970", "0x144d56dc0", "0x212"),
            "BCS_ChobiCondition_SearchResumed": ("0x144d92880", "0x144d56dc0", "0x1f0"),
            "BCS_ChobiCondition_FamRoomDocumentsRead": ("0x144d91630", "0x144d56dc0", "0x211"),
            "BCS_ChobiCondition_NewGame": ("0x144d924e0", "0x144d56d30", "0x198"),
            "BCS_ChobiCondition_AfterRetry": ("0x144d90910", "0x144d56d30", "0x199"),
            "BCS_ChobiCondition_LevelAdvanced": ("0x144d92410", "0x144d56ca0", "0x45a"),
        }
        evals = self.u7["accessor_graph"]["condition_evaluates"]
        self.assertEqual(set(evals), set(expected))
        for name, (va, accessor, offset) in expected.items():
            entry = evals[name]
            self.assertEqual(entry["evaluate_va"], va)
            self.assertEqual(entry["accessor_va"], accessor)
            self.assertEqual(entry["read_offset"], offset)
            short = name.rsplit("_", 1)[-1]
            facts = self.u7["functions"]["evaluate_" + short]
            self.assertEqual(facts["calls"], ["0x144d56780", accessor])
            self.assertEqual(facts["fields"], [offset])

    def test_u6_ctor_defaults(self):
        ctors = self.u6["constructors"]
        expected = {
            "CBS_Command_Wait": ("0x14448f1b0", "0x147564a20",
                                 {"0x80": {"width": 4, "value": "0x0"}}, "0x14447e910"),
            "CBS_Command_Weight": ("0x14448f210", "0x147564d28", {
                "0x80": {"width": 4, "value": "0x3f800000"},
                "0x88": {"width": 8, "value": "0x0"},
                "0x90": {"width": 8, "value": "0x0"},
            }, "0x14447e910"),
            "CBS_Condition_ArgInt": ("0x14448f390", "0x147565610", {
                "0x38": {"width": 8, "value": "0x0"},
                "0x40": {"width": 1, "value": "0x0"},
                "0x44": {"width": 4, "value": "0x0"},
            }, "0x14447e970"),
            "CBS_Condition_ResultIndex": ("0x14448f6f0", "0x147566188", {
                "0x38": {"width": 1, "value": "0x0"},
                "0x3c": {"width": 4, "value": "0x1"},
            }, "0x14447e970"),
            "CBS_Command_Jump": ("0x14448e430", "0x1475637f0", {
                "0x80": {"width": 8, "value": "0x0"},
                "0x88": {"width": 8, "value": "0x0"},
                "0x90": {"width": 8, "value": "0x0"},
                "0x98": {"width": 1, "value": "0x0"},
            }, "0x14447e910"),
            "CBS_Condition_Random": ("0x14448f660", "0x147565ea8", {
                "0x38": {"width": 4, "value": "0x3f000000"},
            }, "0x14447e970"),
        }
        self.assertEqual(set(ctors), set(expected))
        for name, (va, vtable, defaults, base_call) in expected.items():
            ctor = ctors[name]
            self.assertEqual(ctor["va"], va)
            self.assertEqual(ctor["vtable"], vtable)
            self.assertEqual(ctor["defaults"], defaults)
            self.assertEqual(ctor["calls"], ["0x1414f2300", base_call])
        self.assertEqual(ctors["CBS_Command_Weight"]["float_defaults"],
                         {"0x80": "1.0f (0x3f800000)"})
        self.assertEqual(ctors["CBS_Condition_Random"]["float_defaults"],
                         {"0x38": "0.5f (0x3f000000)"})

    def test_remaining_gaps_are_explicit(self):
        for section in (self.u10, self.u4, self.u7, self.u6):
            self.assertTrue(section["remaining"])
            self.assertTrue(all(isinstance(item, str) and item for item in section["remaining"]))

    def test_probe_check_mode(self):
        proc = subprocess.run(
            [sys.executable, str(PROBE_PATH), "--check"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("[p17-agent7-check] OK", proc.stdout)
        self.assertIn("checks=%d failures=0" % self.manifest["verification"]["checks"],
                      proc.stdout)


if __name__ == "__main__":
    unittest.main()
