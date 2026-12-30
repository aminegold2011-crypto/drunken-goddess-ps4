#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p15 agent-24 U08 residual probe: draw weight decay, draw selection, LastDrink.

Scope recovered from the original shipping executable
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe):

  * 0x144dcfe70  draw-weight decay helper (HandCountDrawDecay)
  * 0x144dc3400  BCS_DrinkDataAsset::GetAdditionalSkillRandom (exec thunk 0x144cf7650)
  * 0x144dc37b0  BCS_DrinkDataAsset::GetAdditionalSkills (exec thunk 0x144cf76f0)
  * 0x144e0ffa0  weighted hand fill (draw phase)
  * 0x144e082f0  hand-slot replacement (RandomDrawRate inclusion gate)
  * 0x144daa520  BCS_DrinkerStatusComponent::GetLastDrink (exec thunk 0x144cf80b0)
  * 0x144da9b50  BCS_DrinkerStatusComponent::Drink LastDrink update body
                 (exec thunk 0x144cf70e0 -> native wrapper 0x144da9a40)
  * 0x144daae90  BCS_DrinkerStatusComponent::Reset (exec thunk 0x144cf9f60)
  * 0x144dd00d0  skill eligibility predicate used by replacement

Usage (from the repository root):

  python tools/gameplay/p15_agent24_u08_probe.py --check
  python tools/gameplay/p15_agent24_u08_probe.py --check --exe <shipping exe>
  python tools/gameplay/p15_agent24_u08_probe.py --write-evidence --exe <shipping exe>

--check and --check --exe use only the Python standard library.  The --exe
mode cross-checks every embedded instruction, constant, reflection-table
entry and class string against the original binary bytes.  --write-evidence
regenerates analysis/gameplay/p15_agent24_u08_evidence.json using capstone
(5.0.7 format) and refuses to write if any decoded instruction differs from
the embedded spec.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
ANALYSIS_DIR = REPO_ROOT / "analysis" / "gameplay"
DATA_DIR = ANALYSIS_DIR / "extracted" / "data"
VECTORS_PATH = ANALYSIS_DIR / "p15_agent24_u08_vectors.json"
EVIDENCE_PATH = ANALYSIS_DIR / "p15_agent24_u08_evidence.json"
BAR_VECTORS_PATH = ANALYSIS_DIR / "bar_rule_vectors.json"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import p15_agent24_draw_model as model  # noqa: E402

EVIDENCE_SCHEMA = "p15-agent24-u08-evidence-v1"
EXPECTED_IMAGE_BASE = 0x140000000

# Embedded exe-derived spec (generated once by capstone 5.0.7 from the
# shipping exe; --check --exe verifies it byte-for-byte against the binary).
SPEC = {'instructions': [{'va': '0x144dcfe7c',
                   'size': 2,
                   'hex': '85d2',
                   'disasm': 'test edx, edx',
                   'group': 'decay',
                   'note': 'edx = base weight; signed test before clamp'},
                  {'va': '0x144dcfe81',
                   'size': 4,
                   'hex': '410f48d1',
                   'disasm': 'cmovs edx, r9d',
                   'group': 'decay',
                   'note': 'if base < 0 then base = 0 (r9d=0); max(base,0)'},
                  {'va': '0x144dcfe89',
                   'size': 3,
                   'hex': '0f5bf6',
                   'disasm': 'cvtdq2ps xmm6, xmm6',
                   'group': 'decay',
                   'note': 'xmm6 = (float)edx = f32(max(base,0))'},
                  {'va': '0x144dcfe91',
                   'size': 8,
                   'hex': 'f30f109180000000',
                   'disasm': 'movss xmm2, dword ptr [rcx + 0x80]',
                   'group': 'decay',
                   'note': 'xmm2 = skill->HandCountDrawDecay (float at +0x80)'},
                  {'va': '0x144dcfe99',
                   'size': 8,
                   'hex': 'f30f100d9764b501',
                   'disasm': 'movss xmm1, dword ptr [rip + 0x1b56497]',
                   'group': 'decay',
                   'note': 'xmm1 = 1.0f (0x146926338)'},
                  {'va': '0x144dcfea1',
                   'size': 3,
                   'hex': '0f2fd1',
                   'disasm': 'comiss xmm2, xmm1',
                   'group': 'decay',
                   'note': 'comiss decay,1.0; jae returns base weight (decay >= 1.0 -> no decay)'},
                  {'va': '0x144dcfea9',
                   'size': 3,
                   'hex': '0f2ff0',
                   'disasm': 'comiss xmm6, xmm0',
                   'group': 'decay',
                   'note': 'comiss weight,0; jbe returns weight (base<=0 -> 0)'},
                  {'va': '0x144dcfec8',
                   'size': 4,
                   'hex': '418b4234',
                   'disasm': 'mov eax, dword ptr [r10 + 0x34]',
                   'group': 'decay',
                   'note': 'eax = skill->SkillItemID (+0x34)'},
                  {'va': '0x144dcfecc',
                   'size': 3,
                   'hex': '394234',
                   'disasm': 'cmp dword ptr [rdx + 0x34], eax',
                   'group': 'decay',
                   'note': 'compare hand element SkillItemID (+0x34) with skill id'},
                  {'va': '0x144dcfed1',
                   'size': 3,
                   'hex': '41ffc1',
                   'disasm': 'inc r9d',
                   'group': 'decay',
                   'note': 'copies++ (r9d)'},
                  {'va': '0x144dcfee2',
                   'size': 4,
                   'hex': 'f30f5dd1',
                   'disasm': 'minss xmm2, xmm1',
                   'group': 'decay',
                   'note': 'xmm2 = min(decay, 1.0f)'},
                  {'va': '0x144dcfee6',
                   'size': 5,
                   'hex': '66410f6ec9',
                   'disasm': 'movd xmm1, r9d',
                   'group': 'decay',
                   'note': 'xmm1 = (float)copies (movd r9d + cvtdq2ps)'},
                  {'va': '0x144dcfeee',
                   'size': 8,
                   'hex': 'f30f5f15d263b501',
                   'disasm': 'maxss xmm2, dword ptr [rip + 0x1b563d2]',
                   'group': 'decay',
                   'note': 'xmm2 = max(decay, 0.01f @0x1469262c8)'},
                  {'va': '0x144dcfef9',
                   'size': 5,
                   'hex': 'e8f766a001',
                   'disasm': 'call 0x1467d65f5',
                   'group': 'decay',
                   'note': 'powf(decay, copies) via thunk 0x1467d65f5 -> IAT 0x1468f2980'},
                  {'va': '0x144dcfefe',
                   'size': 4,
                   'hex': 'f30f59c6',
                   'disasm': 'mulss xmm0, xmm6',
                   'group': 'decay',
                   'note': 'xmm0 = powf(decay,copies) * base_weight'},
                  {'va': '0x144dc3421',
                   'size': 7,
                   'hex': '448b8198000000',
                   'disasm': 'mov r8d, dword ptr [rcx + 0x98]',
                   'group': 'getaddrandom',
                   'note': 'AdditionalSkills count at this+0x98'},
                  {'va': '0x144dc35d4',
                   'size': 7,
                   'hex': '498bbe90000000',
                   'disasm': 'mov rdi, qword ptr [r14 + 0x90]',
                   'group': 'getaddrandom',
                   'note': 'AdditionalSkills data ptr at this+0x90'},
                  {'va': '0x144dc35df',
                   'size': 7,
                   'hex': '4d63b698000000',
                   'disasm': 'movsxd r14, dword ptr [r14 + 0x98]',
                   'group': 'getaddrandom',
                   'note': 'AdditionalSkills count at this+0x98, stride 16'},
                  {'va': '0x144dc3634',
                   'size': 3,
                   'hex': '8b5708',
                   'disasm': 'mov edx, dword ptr [rdi + 8]',
                   'group': 'getaddrandom',
                   'note': 'edx = entry->Weight (int at entry+8)'},
                  {'va': '0x144dc363c',
                   'size': 3,
                   'hex': '0f48d3',
                   'disasm': 'cmovs edx, ebx',
                   'group': 'getaddrandom',
                   'note': 'cmovs edx, ebx(0): max(Weight,0)'},
                  {'va': '0x144dc363f',
                   'size': 5,
                   'hex': 'e82cc80000',
                   'disasm': 'call 0x144dcfe70',
                   'group': 'getaddrandom',
                   'note': 'call 0x144dcfe70(skill, weight, &hand)'},
                  {'va': '0x144dc3667',
                   'size': 4,
                   'hex': 'f30f58fe',
                   'disasm': 'addss xmm7, xmm6',
                   'group': 'getaddrandom',
                   'note': 'xmm7 += decayed weight (running total)'},
                  {'va': '0x144dc368f',
                   'size': 2,
                   'hex': '85f6',
                   'disasm': 'test esi, esi',
                   'group': 'getaddrandom',
                   'note': 'if candidate count (esi) == 0 return null'},
                  {'va': '0x144dc3697',
                   'size': 4,
                   'hex': '410f2ff8',
                   'disasm': 'comiss xmm7, xmm8',
                   'group': 'getaddrandom',
                   'note': 'comiss total,0 -> selects weighted path when total > 0'},
                  {'va': '0x144dc36a0',
                   'size': 6,
                   'hex': 'ff1582f7b201',
                   'disasm': 'call qword ptr [rip + 0x1b2f782]',
                   'group': 'getaddrandom',
                   'note': 'call qword ptr [0x1468f2e28] = rand()'},
                  {'va': '0x144dc36a6',
                   'size': 5,
                   'hex': '25ff7f0000',
                   'disasm': 'and eax, 0x7fff',
                   'group': 'getaddrandom',
                   'note': 'rand() & 0x7fff'},
                  {'va': '0x144dc36bd',
                   'size': 8,
                   'hex': 'f30f590deff5b801',
                   'disasm': 'mulss xmm1, dword ptr [rip + 0x1b8f5ef]',
                   'group': 'getaddrandom',
                   'note': 'mulss xmm1, 1/32767f (0x146952cb4) [uniform fallback scale]'},
                  {'va': '0x144dc36c5',
                   'size': 4,
                   'hex': 'f30f2cc1',
                   'disasm': 'cvttss2si eax, xmm1',
                   'group': 'getaddrandom',
                   'note': 'cvttss2si: truncate to int (uniform index)'},
                  {'va': '0x144dc36cb',
                   'size': 3,
                   'hex': '0f4cd8',
                   'disasm': 'cmovl ebx, eax',
                   'group': 'getaddrandom',
                   'note': 'cmovl ebx,eax: clamp negative index to 0? bound branch for idx'},
                  {'va': '0x144dc36de',
                   'size': 6,
                   'hex': 'ff1544f7b201',
                   'disasm': 'call qword ptr [rip + 0x1b2f744]',
                   'group': 'getaddrandom',
                   'note': 'call rand() in weighted path'},
                  {'va': '0x144dc36ec',
                   'size': 5,
                   'hex': '25ff7f0000',
                   'disasm': 'and eax, 0x7fff',
                   'group': 'getaddrandom',
                   'note': 'rand() & 0x7fff'},
                  {'va': '0x144dc36fb',
                   'size': 8,
                   'hex': 'f30f5915b1f5b801',
                   'disasm': 'mulss xmm2, dword ptr [rip + 0x1b8f5b1]',
                   'group': 'getaddrandom',
                   'note': 'xmm2 = r * (1/32767f)'},
                  {'va': '0x144dc3703',
                   'size': 4,
                   'hex': 'f30f59d7',
                   'disasm': 'mulss xmm2, xmm7',
                   'group': 'getaddrandom',
                   'note': 'xmm2 *= total weight -> roll'},
                  {'va': '0x144dc3721',
                   'size': 4,
                   'hex': 'f30f58c8',
                   'disasm': 'addss xmm1, xmm0',
                   'group': 'getaddrandom',
                   'note': 'cumulative += candidate weight'},
                  {'va': '0x144dc3728',
                   'size': 3,
                   'hex': '0f2fd1',
                   'disasm': 'comiss xmm2, xmm1',
                   'group': 'getaddrandom',
                   'note': 'comiss roll, cumulative; jb picks candidate (strict <)'},
                  {'va': '0x144dc3780',
                   'size': 3,
                   'hex': '488bc3',
                   'disasm': 'mov rax, rbx',
                   'group': 'getaddrandom',
                   'note': 'return chosen candidate pointer (rbx)'},
                  {'va': '0x144dc37c6',
                   'size': 3,
                   'hex': '48890a',
                   'disasm': 'mov qword ptr [rdx], rcx',
                   'group': 'getaddskills',
                   'note': 'zero output TArray at rdx'},
                  {'va': '0x144dc37cf',
                   'size': 7,
                   'hex': '418b8798000000',
                   'disasm': 'mov eax, dword ptr [r15 + 0x98]',
                   'group': 'getaddskills',
                   'note': 'this->AdditionalSkills count (+0x98)'},
                  {'va': '0x144dc3830',
                   'size': 3,
                   'hex': '488b3e',
                   'disasm': 'mov rdi, qword ptr [rsi]',
                   'group': 'getaddskills',
                   'note': 'entry Skill pointer (stride 16)'},
                  {'va': '0x144dc3838',
                   'size': 3,
                   'hex': '4c8b0b',
                   'disasm': 'mov r9, qword ptr [rbx]',
                   'group': 'getaddskills',
                   'note': 'existing output data ptr for uniqueness scan'},
                  {'va': '0x144dc3850',
                   'size': 3,
                   'hex': '483938',
                   'disasm': 'cmp qword ptr [rax], rdi',
                   'group': 'getaddskills',
                   'note': 'pointer equality scan in output'},
                  {'va': '0x144dc386c',
                   'size': 3,
                   'hex': '453b06',
                   'disasm': 'cmp r8d, dword ptr [r14]',
                   'group': 'getaddskills',
                   'note': 'count comparison in uniqueness scan'},
                  {'va': '0x144dc3884',
                   'size': 4,
                   'hex': '48634b08',
                   'disasm': 'movsxd rcx, dword ptr [rbx + 8]',
                   'group': 'getaddskills',
                   'note': 'output count index'},
                  {'va': '0x144dc38a2',
                   'size': 7,
                   'hex': '498bbfa0000000',
                   'disasm': 'mov rdi, qword ptr [r15 + 0xa0]',
                   'group': 'getaddskills',
                   'note': 'this->AdditionalSpecialSkill pointer (+0xa0) appended after AdditionalSkills'},
                  {'va': '0x144dc38ec',
                   'size': 4,
                   'hex': '4c8d430c',
                   'disasm': 'lea r8, [rbx + 0xc]',
                   'group': 'getaddskills',
                   'note': 'lea r8,[rbx+0xc] (output TArray capacity?)'},
                  {'va': '0x144e100f6',
                   'size': 4,
                   'hex': '44386648',
                   'disasm': 'cmp byte ptr [rsi + 0x48], r12b',
                   'group': 'handgen',
                   'note': 'drink enabled byte at drink+0x48 must be non-zero'},
                  {'va': '0x144e10130',
                   'size': 4,
                   'hex': '837f0800',
                   'disasm': 'cmp dword ptr [rdi + 8], 0',
                   'group': 'handgen',
                   'note': 'AdditionalSkills entry Weight int at +8 must be > 0'},
                  {'va': '0x144e10146',
                   'size': 4,
                   'hex': '458b4a34',
                   'disasm': 'mov r9d, dword ptr [r10 + 0x34]',
                   'group': 'handgen',
                   'note': 'SkillItemID (skill+0x34) must be non-zero; lookup maps to item(s)'},
                  {'va': '0x144e1022c',
                   'size': 7,
                   'hex': '418b977c020000',
                   'disasm': 'mov edx, dword ptr [r15 + 0x27c]',
                   'group': 'handgen',
                   'note': 'edx = field +0x27c'},
                  {'va': '0x144e10238',
                   'size': 7,
                   'hex': '41039778020000',
                   'disasm': 'add edx, dword ptr [r15 + 0x278]',
                   'group': 'handgen',
                   'note': 'edx += field +0x278 -> n = clamp(sum,0,5)'},
                  {'va': '0x144e102a0',
                   'size': 7,
                   'hex': '418b9f34020000',
                   'disasm': 'mov ebx, dword ptr [r15 + 0x234]',
                   'group': 'handgen',
                   'note': 'ebx = hand limit field +0x234'},
                  {'va': '0x144e102b4',
                   'size': 6,
                   'hex': '039850020000',
                   'disasm': 'add ebx, dword ptr [rax + 0x250]',
                   'group': 'handgen',
                   'note': "ebx += 0x144e0b870 object's +0x250 bonus limit"},
                  {'va': '0x144e102bf',
                   'size': 7,
                   'hex': '412b9f08030000',
                   'disasm': 'sub ebx, dword ptr [r15 + 0x308]',
                   'group': 'handgen',
                   'note': 'ebx -= current hand count (+0x308) -> free slots'},
                  {'va': '0x144e10288',
                   'size': 9,
                   'hex': 'f3440f100d232ab401',
                   'disasm': 'movss xmm9, dword ptr [rip + 0x1b42a23]',
                   'group': 'handgen',
                   'note': 'xmm9 = 1/32767f (0x146952cb4)'},
                  {'va': '0x144e10453',
                   'size': 5,
                   'hex': 'e818fafbff',
                   'disasm': 'call 0x144dcfe70',
                   'group': 'handgen',
                   'note': 'call 0x144dcfe70(candidate, weight, &handCopy) per candidate'},
                  {'va': '0x144e1049a',
                   'size': 4,
                   'hex': '410f2ff8',
                   'disasm': 'comiss xmm7, xmm8',
                   'group': 'handgen',
                   'note': 'comiss total,0; <=0 aborts pick loop'},
                  {'va': '0x144e104a4',
                   'size': 6,
                   'hex': 'ff157e29ae01',
                   'disasm': 'call qword ptr [rip + 0x1ae297e]',
                   'group': 'handgen',
                   'note': 'call rand() via IAT 0x1468f2e28'},
                  {'va': '0x144e104b0',
                   'size': 5,
                   'hex': '25ff7f0000',
                   'disasm': 'and eax, 0x7fff',
                   'group': 'handgen',
                   'note': 'rand() & 0x7fff'},
                  {'va': '0x144e104c5',
                   'size': 5,
                   'hex': 'f3410f59d1',
                   'disasm': 'mulss xmm2, xmm9',
                   'group': 'handgen',
                   'note': 'xmm2 *= 1/32767f (xmm9)'},
                  {'va': '0x144e104ca',
                   'size': 4,
                   'hex': 'f30f59d7',
                   'disasm': 'mulss xmm2, xmm7',
                   'group': 'handgen',
                   'note': 'xmm2 *= total'},
                  {'va': '0x144e104ed',
                   'size': 4,
                   'hex': 'f30f58c8',
                   'disasm': 'addss xmm1, xmm0',
                   'group': 'handgen',
                   'note': 'cumulative += candidate weight'},
                  {'va': '0x144e104f1',
                   'size': 3,
                   'hex': '0f2fd1',
                   'disasm': 'comiss xmm2, xmm1',
                   'group': 'handgen',
                   'note': 'comiss roll, cumulative; jb picks candidate'},
                  {'va': '0x144e1050c',
                   'size': 5,
                   'hex': 'e8bfc6ffff',
                   'disasm': 'call 0x144e0cbd0',
                   'group': 'handgen',
                   'note': 'call 0x144e0cbd0(progress, chosen, 0) creates chosen item'},
                  {'va': '0x144e10545',
                   'size': 3,
                   'hex': '8d4801',
                   'disasm': 'lea ecx, [rax + 1]',
                   'group': 'handgen',
                   'note': 'hand count increment (lea ecx,[rax+1])'},
                  {'va': '0x144e105b2',
                   'size': 8,
                   'hex': '4180bf1a04000000',
                   'disasm': 'cmp byte ptr [r15 + 0x41a], 0',
                   'group': 'handgen',
                   'note': 'flag +0x41a broadcast-once check'},
                  {'va': '0x144e105c3',
                   'size': 8,
                   'hex': '41c6871a04000001',
                   'disasm': 'mov byte ptr [r15 + 0x41a], 1',
                   'group': 'handgen',
                   'note': 'flag +0x41a = 1'},
                  {'va': '0x144e105d3',
                   'size': 5,
                   'hex': 'e8d8284ffd',
                   'disasm': 'call 0x142302eb0',
                   'group': 'handgen',
                   'note': 'broadcast delegate at +0xb0 (0x142302eb0)'},
                  {'va': '0x144e105e3',
                   'size': 5,
                   'hex': 'e8c8284ffd',
                   'disasm': 'call 0x142302eb0',
                   'group': 'handgen',
                   'note': 'broadcast delegate at +0x178 (0x142302eb0)'},
                  {'va': '0x144e08316',
                   'size': 7,
                   'hex': '488bb9f0020000',
                   'disasm': 'mov rdi, qword ptr [rcx + 0x2f0]',
                   'group': 'replace',
                   'note': 'skills array data ptr at progress+0x2f0'},
                  {'va': '0x144e0837c',
                   'size': 4,
                   'hex': '4439637c',
                   'disasm': 'cmp dword ptr [rbx + 0x7c], r12d',
                   'group': 'replace',
                   'note': 'cmp skill->RandomDrawRate (+0x7c), 0; jle skip'},
                  {'va': '0x144e08380',
                   'size': 6,
                   'hex': '0f8eac000000',
                   'disasm': 'jle 0x144e08432',
                   'group': 'replace',
                   'note': 'jle skip: RandomDrawRate is a signed >0 inclusion gate'},
                  {'va': '0x144e08386',
                   'size': 7,
                   'hex': '4438a3a1000000',
                   'disasm': 'cmp byte ptr [rbx + 0xa1], r12b',
                   'group': 'replace',
                   'note': 'skill flag +0xa1 must be non-zero'},
                  {'va': '0x144e08396',
                   'size': 5,
                   'hex': 'e8357dfcff',
                   'disasm': 'call 0x144dd00d0',
                   'group': 'replace',
                   'note': 'call 0x144dd00d0(skill) eligibility predicate'},
                  {'va': '0x144e084e9',
                   'size': 7,
                   'hex': '498bb7e0020000',
                   'disasm': 'mov rsi, qword ptr [r15 + 0x2e0]',
                   'group': 'replace',
                   'note': 'fallback drinks array data ptr at progress+0x2e0'},
                  {'va': '0x144e085cc',
                   'size': 7,
                   'hex': '488b9ba0000000',
                   'disasm': 'mov rbx, qword ptr [rbx + 0xa0]',
                   'group': 'replace',
                   'note': 'drink->AdditionalSpecialSkill pointer (+0xa0)'},
                  {'va': '0x144e085dc',
                   'size': 7,
                   'hex': '4438a3a1000000',
                   'disasm': 'cmp byte ptr [rbx + 0xa1], r12b',
                   'group': 'replace',
                   'note': 'special skill flag +0xa1 must be non-zero'},
                  {'va': '0x144e085ec',
                   'size': 5,
                   'hex': 'e8df7afcff',
                   'disasm': 'call 0x144dd00d0',
                   'group': 'replace',
                   'note': 'call 0x144dd00d0(special) eligibility predicate'},
                  {'va': '0x144e087b4',
                   'size': 7,
                   'hex': '80bba100000000',
                   'disasm': 'cmp byte ptr [rbx + 0xa1], 0',
                   'group': 'replace',
                   'note': 'hand slot flag +0xa1 must be non-zero'},
                  {'va': '0x144e087c4',
                   'size': 5,
                   'hex': 'e80779fcff',
                   'disasm': 'call 0x144dd00d0',
                   'group': 'replace',
                   'note': 'call 0x144dd00d0(hand slot)'},
                  {'va': '0x144e08788',
                   'size': 8,
                   'hex': 'f30f103524a5b401',
                   'disasm': 'movss xmm6, dword ptr [rip + 0x1b4a524]',
                   'group': 'replace',
                   'note': 'xmm6 = 1/32767f (0x146952cb4)'},
                  {'va': '0x144e087de',
                   'size': 6,
                   'hex': 'ff1544a6ae01',
                   'disasm': 'call qword ptr [rip + 0x1aea644]',
                   'group': 'replace',
                   'note': 'call rand() via IAT 0x1468f2e28'},
                  {'va': '0x144e087e4',
                   'size': 5,
                   'hex': '25ff7f0000',
                   'disasm': 'and eax, 0x7fff',
                   'group': 'replace',
                   'note': 'rand() & 0x7fff'},
                  {'va': '0x144e08800',
                   'size': 4,
                   'hex': 'f30f2cc1',
                   'disasm': 'cvttss2si eax, xmm1',
                   'group': 'replace',
                   'note': 'cvttss2si truncates uniform index'},
                  {'va': '0x144e08806',
                   'size': 3,
                   'hex': '0f4cf8',
                   'disasm': 'cmovl edi, eax',
                   'group': 'replace',
                   'note': 'cmovl edi,eax bound fixup'},
                  {'va': '0x144e08820',
                   'size': 5,
                   'hex': 'e8ab430000',
                   'disasm': 'call 0x144e0cbd0',
                   'group': 'replace',
                   'note': 'call 0x144e0cbd0(progress, chosen, 0) creates replacement'},
                  {'va': '0x144e08872',
                   'size': 4,
                   'hex': '48891cd0',
                   'disasm': 'mov qword ptr [rax + rdx*8], rbx',
                   'group': 'replace',
                   'note': 'append old slot to replaced-history array (+0x310)'},
                  {'va': '0x144e0888e',
                   'size': 3,
                   'hex': '83f840',
                   'disasm': 'cmp eax, 0x40',
                   'group': 'replace',
                   'note': 'cap check: replaced history trimmed to last 0x40'},
                  {'va': '0x144e088e2',
                   'size': 4,
                   'hex': '4c8934f3',
                   'disasm': 'mov qword ptr [rbx + rsi*8], r14',
                   'group': 'replace',
                   'note': 'replace hand slot [i] with new item'},
                  {'va': '0x144e0891e',
                   'size': 8,
                   'hex': '41c6871a04000001',
                   'disasm': 'mov byte ptr [r15 + 0x41a], 1',
                   'group': 'replace',
                   'note': 'flag +0x41a = 1 when previously 0'},
                  {'va': '0x144e08935',
                   'size': 7,
                   'hex': '498d8f78010000',
                   'disasm': 'lea rcx, [r15 + 0x178]',
                   'group': 'replace',
                   'note': 'broadcast delegate at +0x178'},
                  {'va': '0x144e08946',
                   'size': 7,
                   'hex': '498d8f88010000',
                   'disasm': 'lea rcx, [r15 + 0x188]',
                   'group': 'replace',
                   'note': 'broadcast delegate at +0x188'},
                  {'va': '0x144daa544',
                   'size': 5,
                   'hex': 'e8c7f5f9ff',
                   'disasm': 'call 0x144d49b10',
                   'group': 'getlast',
                   'note': 'get player object via 0x144d49b10'},
                  {'va': '0x144daa551',
                   'size': 7,
                   'hex': '448b807c030000',
                   'disasm': 'mov r8d, dword ptr [rax + 0x37c]',
                   'group': 'getlast',
                   'note': 'player key = dword [player+0x37c]'},
                  {'va': '0x144daa558',
                   'size': 6,
                   'hex': '8b8740010000',
                   'disasm': 'mov eax, dword ptr [rdi + 0x140]',
                   'group': 'getlast',
                   'note': 'TMap at this+0x138: size at +0x140'},
                  {'va': '0x144daa566',
                   'size': 7,
                   'hex': '488b9778010000',
                   'disasm': 'mov rdx, qword ptr [rdi + 0x178]',
                   'group': 'getlast',
                   'note': 'TMap buckets ptr at +0x178'},
                  {'va': '0x144daa58e',
                   'size': 7,
                   'hex': '488b9738010000',
                   'disasm': 'mov rdx, qword ptr [rdi + 0x138]',
                   'group': 'getlast',
                   'note': 'TMap entries base at +0x138, stride 0x20'},
                  {'va': '0x144daa5a0',
                   'size': 3,
                   'hex': '4863c8',
                   'disasm': 'movsxd rcx, eax',
                   'group': 'getlast',
                   'note': 'entry key offset 0'},
                  {'va': '0x144daa5aa',
                   'size': 3,
                   'hex': '443901',
                   'disasm': 'cmp dword ptr [rcx], r8d',
                   'group': 'getlast',
                   'note': 'compare entry key with player key'},
                  {'va': '0x144daa5df',
                   'size': 3,
                   'hex': '8b7808',
                   'disasm': 'mov edi, dword ptr [rax + 8]',
                   'group': 'getlast',
                   'note': 'TArray count at entry+8+8 = entry+0x10 (value at entry+8)'},
                  {'va': '0x144da9c73',
                   'size': 6,
                   'hex': '8b907c030000',
                   'disasm': 'mov edx, dword ptr [rax + 0x37c]',
                   'group': 'drink',
                   'note': 'edx = player key dword [player+0x37c]'},
                  {'va': '0x144da9c79',
                   'size': 7,
                   'hex': '498d8f38010000',
                   'disasm': 'lea rcx, [r15 + 0x138]',
                   'group': 'drink',
                   'note': 'lea rcx,[r15+0x138] TMap last-drink map'},
                  {'va': '0x144da9c87',
                   'size': 5,
                   'hex': 'e8f4f0ffff',
                   'disasm': 'call 0x144da8d80',
                   'group': 'drink',
                   'note': 'call 0x144da8d80 = TMap::FindOrAdd(map,key,&key)'},
                  {'va': '0x144da9cb5',
                   'size': 5,
                   'hex': 'e8465b39fc',
                   'disasm': 'call 0x14113f800',
                   'group': 'drink',
                   'note': 'call 0x14113f800 TArray grow/append helper'},
                  {'va': '0x144da9cca',
                   'size': 5,
                   'hex': 'e8c1bdd4ff',
                   'disasm': 'call 0x144af5a90',
                   'group': 'drink',
                   'note': 'call 0x144af5a90 copy incoming pointers to data+oldCount*8'},
                  {'va': '0x144da9ccf',
                   'size': 7,
                   'hex': '498b9fa8000000',
                   'disasm': 'mov rbx, qword ptr [r15 + 0xa8]',
                   'group': 'drink',
                   'note': 'after append, loop continues with next fields'},
                  {'va': '0x144daaeb0',
                   'size': 7,
                   'hex': '488db938010000',
                   'disasm': 'lea rdi, [rcx + 0x138]',
                   'group': 'reset',
                   'note': 'lea rdi,[rcx+0x138] last-drink map base'},
                  {'va': '0x144daaed9',
                   'size': 5,
                   'hex': 'e85226d4ff',
                   'disasm': 'call 0x144aed530',
                   'group': 'reset',
                   'note': 'call 0x144aed530 clear TMap storage'},
                  {'va': '0x144daaeec',
                   'size': 5,
                   'hex': 'e87fe5d3ff',
                   'disasm': 'call 0x144ae9470',
                   'group': 'reset',
                   'note': 'call 0x144ae9470 free TMap buckets'},
                  {'va': '0x144cf9f60',
                   'size': 4,
                   'hex': '488b4220',
                   'disasm': 'mov rax, qword ptr [rdx + 0x20]',
                   'group': 'reset',
                   'note': 'Reset exec thunk entry; jmp 0x144daae90 at 0x144cf9f75'},
                  {'va': '0x144dd00d0',
                   'size': 6,
                   'hex': '8b81b0000000',
                   'disasm': 'mov eax, dword ptr [rcx + 0xb0]',
                   'group': 'helper',
                   'note': '0x144dd00d0 entry: eax = skill+0xb0 map state'},
                  {'va': '0x144dd011a',
                   'size': 4,
                   'hex': '803c1100',
                   'disasm': 'cmp byte ptr [rcx + rdx], 0',
                   'group': 'helper',
                   'note': 'TSet entry value byte compare to 0'},
                  {'va': '0x144dd012c',
                   'size': 7,
                   'hex': '418b80f0000000',
                   'disasm': 'mov eax, dword ptr [r8 + 0xf0]',
                   'group': 'helper',
                   'note': 'eax = [r8+0xf0] (count/flag of lookup set?)'},
                  {'va': '0x144dd016a',
                   'size': 5,
                   'hex': '42803c0901',
                   'disasm': 'cmp byte ptr [rcx + r9], 1',
                   'group': 'helper',
                   'note': 'entry byte == 1 returns true'}],
 'edges': [{'va': '0x144cf76c8',
            'size': 5,
            'hex': 'e833bd0c00',
            'disasm': 'call 0x144dc3400',
            'group': 'exec_thunks',
            'edge': '0x144cf7650 -> 0x144dc3400'},
           {'va': '0x144cf7715',
            'size': 5,
            'hex': 'e896c00c00',
            'disasm': 'call 0x144dc37b0',
            'group': 'exec_thunks',
            'edge': '0x144cf76f0 -> 0x144dc37b0'},
           {'va': '0x144cf7251',
            'size': 5,
            'hex': 'e8ea270b00',
            'disasm': 'call 0x144da9a40',
            'group': 'exec_thunks',
            'edge': '0x144cf70e0 -> 0x144da9a40'},
           {'va': '0x144cf80d5',
            'size': 5,
            'hex': 'e846240b00',
            'disasm': 'call 0x144daa520',
            'group': 'exec_thunks',
            'edge': '0x144cf80b0 -> 0x144daa520'},
           {'va': '0x144cf9f75',
            'size': 5,
            'hex': 'e9160f0b00',
            'disasm': 'jmp 0x144daae90',
            'group': 'exec_thunks',
            'edge': '0x144cf9f60 -> 0x144daae90'},
           {'va': '0x144da9b0a',
            'size': 5,
            'hex': 'e841000000',
            'disasm': 'call 0x144da9b50',
            'group': 'drink_flow',
            'edge': '0x144da9a40 -> 0x144da9b50'},
           {'va': '0x144da9c87',
            'size': 5,
            'hex': 'e8f4f0ffff',
            'disasm': 'call 0x144da8d80',
            'group': 'drink_flow',
            'edge': '0x144da9b50 -> 0x144da8d80'},
           {'va': '0x144da9bc6',
            'size': 5,
            'hex': 'e8355c39fc',
            'disasm': 'call 0x14113f800',
            'group': 'drink_flow',
            'edge': '0x144da9b50 -> 0x14113f800'},
           {'va': '0x144da9cca',
            'size': 5,
            'hex': 'e8c1bdd4ff',
            'disasm': 'call 0x144af5a90',
            'group': 'drink_flow',
            'edge': '0x144da9b50 -> 0x144af5a90'},
           {'va': '0x144daa631',
            'size': 5,
            'hex': 'e85ab4d4ff',
            'disasm': 'call 0x144af5a90',
            'group': 'drink_flow',
            'edge': '0x144daa520 -> 0x144af5a90'},
           {'va': '0x144daaed9',
            'size': 5,
            'hex': 'e85226d4ff',
            'disasm': 'call 0x144aed530',
            'group': 'drink_flow',
            'edge': '0x144daae90 -> 0x144aed530'},
           {'va': '0x144daaeec',
            'size': 5,
            'hex': 'e87fe5d3ff',
            'disasm': 'call 0x144ae9470',
            'group': 'drink_flow',
            'edge': '0x144daae90 -> 0x144ae9470'},
           {'va': '0x144df8861',
            'size': 5,
            'hex': 'e83a770100',
            'disasm': 'call 0x144e0ffa0',
            'group': 'handgen_callers',
            'edge': '0x144df8240 -> 0x144e0ffa0'},
           {'va': '0x144d1d152',
            'size': 5,
            'hex': 'e899b10e00',
            'disasm': 'call 0x144e082f0',
            'group': 'handgen_callers',
            'edge': '0x144d1d0e0 -> 0x144e082f0'},
           {'va': '0x144dd222c',
            'size': 5,
            'hex': 'e8bf600300',
            'disasm': 'call 0x144e082f0',
            'group': 'handgen_callers',
            'edge': '0x144dd20f0 -> 0x144e082f0'},
           {'va': '0x144e101b4',
            'size': 5,
            'hex': 'e8279effff',
            'disasm': 'call 0x144e09fe0',
            'group': 'handgen_internal',
            'edge': '0x144e0ffa0 -> 0x144e09fe0'},
           {'va': '0x144e1050c',
            'size': 5,
            'hex': 'e8bfc6ffff',
            'disasm': 'call 0x144e0cbd0',
            'group': 'handgen_internal',
            'edge': '0x144e0ffa0 -> 0x144e0cbd0'},
           {'va': '0x144e08820',
            'size': 5,
            'hex': 'e8ab430000',
            'disasm': 'call 0x144e0cbd0',
            'group': 'handgen_internal',
            'edge': '0x144e082f0 -> 0x144e0cbd0'},
           {'va': '0x144e08396',
            'size': 5,
            'hex': 'e8357dfcff',
            'disasm': 'call 0x144dd00d0',
            'group': 'handgen_internal',
            'edge': '0x144e082f0 -> 0x144dd00d0'}],
 'constants': [{'name': 'f32_one',
                'va': '0x146926338',
                'size': 4,
                'hex': '0000803f',
                'f32': 1.0,
                'note': '1.0f upper clamp for HandCountDrawDecay'},
               {'name': 'f32_min_decay',
                'va': '0x1469262c8',
                'size': 4,
                'hex': '0ad7233c',
                'f32': 0.009999999776482582,
                'note': '0.01f lower clamp for HandCountDrawDecay'},
               {'name': 'f32_inv_32767',
                'va': '0x146952cb4',
                'size': 4,
                'hex': '00010038',
                'f32': 3.0518509447574615e-05,
                'note': '1/32767f uniform scaling constant'},
               {'name': 'iat_rand',
                'va': '0x1468f2e28',
                'size': 8,
                'hex': '22b1620800000000',
                'note': 'IAT slot holding rand() pointer'},
               {'name': 'iat_powf',
                'va': '0x1468f2980',
                'size': 8,
                'hex': 'a6b0620800000000',
                'note': 'IAT slot holding powf() pointer'}],
 'tables': {'drink': {'class': 'BCS_DrinkDataAsset',
                      'class_wide_string_va': '0x1478beb70',
                      'table_va': '0x1478beb10',
                      'entry_count': 6,
                      'table_end_va': '0x1478beb70',
                      'entries': [{'index': 0,
                                   'name': 'GetAdditionalSkillRandom',
                                   'name_va': '0x1478b12e0',
                                   'thunk': '0x144cf7650'},
                                  {'index': 1,
                                   'name': 'GetAdditionalSkills',
                                   'name_va': '0x1478b14c8',
                                   'thunk': '0x144cf76f0'},
                                  {'index': 2,
                                   'name': 'GetBlessingMultiplier',
                                   'name_va': '0x1478b1668',
                                   'thunk': '0x144cf78f0'},
                                  {'index': 3,
                                   'name': 'HasAdditionalSkill',
                                   'name_va': '0x1478b1840',
                                   'thunk': '0x144cf8a40'},
                                  {'index': 4, 'name': 'PlayEffects', 'name_va': '0x1478b1a98', 'thunk': '0x144cf9910'},
                                  {'index': 5,
                                   'name': 'ResetToDefault',
                                   'name_va': '0x146ed04f8',
                                   'thunk': '0x144cf9fe0'}]},
            'drinker': {'class': 'BCS_DrinkerStatusComponent',
                        'class_wide_string_va': '0x1478c0c10',
                        'table_va': '0x1478c0ae0',
                        'entry_count': 19,
                        'table_end_va': '0x1478c0c10',
                        'entries': [{'index': 0,
                                     'name': 'AddAlcoholMax',
                                     'name_va': '0x1478b4730',
                                     'thunk': '0x144cf66d0'},
                                    {'index': 1,
                                     'name': 'AddCurrentAlcohol',
                                     'name_va': '0x1478b4780',
                                     'thunk': '0x144cf6960'},
                                    {'index': 2, 'name': 'Bust', 'name_va': '0x1478b4794', 'thunk': '0x144cf6d10'},
                                    {'index': 3, 'name': 'CanDrink', 'name_va': '0x1478b4878', 'thunk': '0x144cf6d30'},
                                    {'index': 4, 'name': 'Drink', 'name_va': '0x14789d980', 'thunk': '0x144cf70e0'},
                                    {'index': 5,
                                     'name': 'GetAlcoholOverflow',
                                     'name_va': '0x14789d8d0',
                                     'thunk': '0x144cf7770'},
                                    {'index': 6,
                                     'name': 'GetAlcoholPercent',
                                     'name_va': '0x14789da10',
                                     'thunk': '0x144cf77a0'},
                                    {'index': 7,
                                     'name': 'GetLastDrink',
                                     'name_va': '0x14789dbd0',
                                     'thunk': '0x144cf80b0'},
                                    {'index': 8,
                                     'name': 'GetLastDrinkAlcoholSum',
                                     'name_va': '0x14789e188',
                                     'thunk': '0x144cf8130'},
                                    {'index': 9, 'name': 'Init', 'name_va': '0x14696420c', 'thunk': '0x144cf8b00'},
                                    {'index': 10,
                                     'name': 'IsBustable',
                                     'name_va': '0x14789ef38',
                                     'thunk': '0x144cf8d00'},
                                    {'index': 11, 'name': 'IsBusted', 'name_va': '0x14789f420', 'thunk': '0x144cf8d30'},
                                    {'index': 12, 'name': 'LevelUp', 'name_va': '0x14789f630', 'thunk': '0x144cf9000'},
                                    {'index': 13,
                                     'name': 'PreviewAlcoholDelta',
                                     'name_va': '0x14789ffc8',
                                     'thunk': '0x144cf9bc0'},
                                    {'index': 14, 'name': 'Reset', 'name_va': '0x14694c4ec', 'thunk': '0x144cf9f60'},
                                    {'index': 15,
                                     'name': 'SetAlcoholMax',
                                     'name_va': '0x1478a0f60',
                                     'thunk': '0x144cfa570'},
                                    {'index': 16,
                                     'name': 'SetCurrentAlcohol',
                                     'name_va': '0x1478a1838',
                                     'thunk': '0x144cfa750'},
                                    {'index': 17,
                                     'name': 'SetTotalTP',
                                     'name_va': '0x1478a1e60',
                                     'thunk': '0x144cfab30'},
                                    {'index': 18,
                                     'name': 'WouldBustOnDrink',
                                     'name_va': '0x1478a32d0',
                                     'thunk': '0x144cfb360'}]}},
 'strings': [{'name': 'BCS_DrinkDataAsset',
              'va': '0x1478beb70',
              'text': 'BCS_DrinkDataAsset',
              'hex': '4200430053005f004400720069006e006b004400610074006100410073007300650074000000'},
             {'name': 'BCS_DrinkerStatusComponent',
              'va': '0x1478c0c10',
              'text': 'BCS_DrinkerStatusComponent',
              'hex': '4200430053005f004400720069006e006b006500720053007400610074007500730043006f006d0070006f006e0065006e0074000000'},
             {'name': 'BCS_SkillItemDataAsset',
              'va': '0x14791fc50',
              'text': 'BCS_SkillItemDataAsset',
              'hex': '4200430053005f0053006b0069006c006c004900740065006d004400610074006100410073007300650074000000'}]}

FUNCTION_META = [
    {
        "name": "ComputeDecayedDrawWeight",
        "va": "0x144dcfe70",
        "group": "decay",
        "confidence": "high",
        "role": "Draw-weight decay helper: base weight multiplied by powf(clamp(HandCountDrawDecay, 0.01, 1.0), copies already in hand).",
        "abi": "rcx=BCS_SkillItemDataAsset* skill, edx=int32 baseWeight, r8=TArray<SkillItem*>* hand; returns float in xmm0",
        "behavior": (
            "w = (float)max(baseWeight, 0); if skill == null return w; "
            "decay = skill->HandCountDrawDecay (+0x80); if decay >= 1.0f return w; "
            "if w <= 0.0f return w; copies = number of non-null hand elements with "
            "elem->SkillItemID (+0x34) == skill->SkillItemID (+0x34); if copies == 0 return w; "
            "return w * powf(max(min(decay, 1.0f), 0.01f), (float)copies)."
        ),
    },
    {
        "name": "BCS_DrinkDataAsset::GetAdditionalSkillRandom",
        "va": "0x144dc3400",
        "exec_thunk": "0x144cf7650",
        "group": "getaddrandom",
        "confidence": "high",
        "role": "Drink-local weighted pick from AdditionalSkills using decayed weights; uniform fallback over all non-null entries when total weight <= 0.",
        "abi": "rcx=BCS_DrinkDataAsset* this, rdx=UObject* context (null -> empty hand); returns BCS_SkillItemDataAsset*",
        "behavior": (
            "Resolve hand from context's virtual +0x170 -> weak ptr +0x228 (copied as 8-byte hand array); "
            "for each AdditionalSkills entry (data +0x90, count +0x98, stride 16: +0 skill ptr, +8 int Weight): "
            "skip null skill, clamp Weight<0 to 0, weight = ComputeDecayedDrawWeight(skill, weight, hand), "
            "append candidate, total += weight; if no candidates return null; "
            "if total > 0: roll = (rand() & 0x7fff) * (1/32767f) * total; cumulative += weight for each "
            "candidate with weight > 0; first candidate with roll < cumulative wins, otherwise last positive; "
            "if total <= 0: idx = min(trunc((rand() & 0x7fff) * n * (1/32767f)), n-1) over all candidates."
        ),
    },
    {
        "name": "BCS_DrinkDataAsset::GetAdditionalSkills",
        "va": "0x144dc37b0",
        "exec_thunk": "0x144cf76f0",
        "group": "getaddskills",
        "confidence": "high",
        "role": "Returns unique non-null skill pointers from AdditionalSkills (+0x90/+0x98) followed by AdditionalSpecialSkill (+0xa0).",
        "abi": "rcx=BCS_DrinkDataAsset* this, rdx=TArray<BCS_SkillItemDataAsset*>* out",
        "behavior": (
            "Zero out array; iterate AdditionalSkills entries (stride 16), skip null skill pointers; "
            "append each skill not already present by pointer; then if AdditionalSpecialSkill != null "
            "and not already present append it."
        ),
    },
    {
        "name": "ProgressHandFill_144e0ffa0",
        "va": "0x144e0ffa0",
        "group": "handgen",
        "confidence": "high",
        "role": "Weighted hand fill: clears hand/replaced state and appends up to clamp(field_278 + field_27c, 0, 5) weighted picks, bounded by hand limit +0x234 (+ bonus +0x250) minus current hand count.",
        "abi": "rcx=progress object (r15); called from 0x144df8240 at 0x144df8861; returns void",
        "behavior": (
            "Clear hand (+0x300/+0x308/+0x310), set +0x31c.. counters and +0x328=-1. "
            "Build candidates from drink pool [+0x2d0]: each drink must be BCS_DrinkDataAsset and have byte +0x48 != 0; "
            "for each AdditionalSkills entry require Weight (+8) > 0, non-null skill, SkillItemID (+0x34) != 0; "
            "resolve the SkillItemID through the map/TSet at +0x4c0 via 0x144e09fe0 and append candidate(s) with weight = Weight; "
            "integer total += Weight. Fill loop: n = clamp(dword +0x278 + dword +0x27c, 0, 5); while passes < n and "
            "(max(+0x234 + bonus(0x144e0b870)->+0x250, 0) - hand count) > 0: recompute decayed weights with "
            "0x144dcfe70(candidate, weight, &handCopy); if total <= 0 stop; roll = (rand()&0x7fff)*(1/32767f)*total; "
            "first positive-weight candidate with roll < cumulative (else last positive); create item via "
            "0x144e0cbd0(progress, chosen, 0) and append to hand. Finally set +0x41a=1 (if 0) and broadcast delegates +0xb0, +0x178."
        ),
    },
    {
        "name": "ProgressHandReplace_144e082f0",
        "va": "0x144e082f0",
        "group": "replace",
        "confidence": "high",
        "role": "Uniform hand-slot replacement from RandomDrawRate>0 skill pool and AdditionalSpecialSkill of eligible drinks; RandomDrawRate acts only as a signed >0 inclusion gate.",
        "abi": "rcx=progress object (r15); callers 0x144d1d0e0 (exec thunk for ClearCurrentSkillItems) at 0x144d1d152 and 0x144dd20f0 at 0x144dd222c",
        "behavior": (
            "Phase 1: iterate skill array [+0x2f0/+0x2f8]; keep skill only when dword +0x7c (RandomDrawRate) > 0 "
            "(signed jle skips), byte +0xa1 != 0 and 0x144dd00d0(skill) is true; dedup by SkillItemID (+0x34). "
            "Phase 2: choose drinks list (player branch via virtual +0x170 -> 0x144d49b10 -> virtual +0x2e8; "
            "else fallback [+0x2e0]); for each drink require +0x48 != 0 and +0x49 == 0; take AdditionalSpecialSkill (+0xa0); "
            "require +0xa1 != 0 and 0x144dd00d0(special); dedup by SkillItemID; append. "
            "Replacement loop over hand slots (+0x300): slot must be non-null, +0xa1 != 0 and 0x144dd00d0(slot) true; "
            "if candidates non-empty idx = min(trunc((rand()&0x7fff) * n * (1/32767f)), n-1) else idx = 0 "
            "(with empty candidates idx=0 yields null from 0x144e0cbd0 and no replacement); new = 0x144e0cbd0(r15, candidates[idx], 0); "
            "if new != null append old slot to replaced history (+0x310, trimmed to last 0x40) and store new at hand[i]. "
            "Broadcast +0xb0 (only if +0x41a was 0, then set +0x41a=1), +0x178, +0x188."
        ),
    },
    {
        "name": "BCS_DrinkerStatusComponent::GetLastDrink",
        "va": "0x144daa520",
        "exec_thunk": "0x144cf80b0",
        "group": "getlast",
        "confidence": "high",
        "role": "Returns a copy of the per-player LastDrink TArray (map at component+0x138 keyed by player+0x37c).",
        "abi": "rcx=BCS_DrinkerStatusComponent* this, rdx=out struct {TArray<Drink*>}; returns rdx",
        "behavior": (
            "player = 0x144d49b10([this+0xb0]); if null -> empty; key = dword [player+0x37c]; "
            "if map size (+0x140) == 0 return empty; bucket lookup via table [+0x178]/+0x180; entry stride 0x20, "
            "key at +0, next hash +0x18, value TArray header at entry+8 (data at entry+8, count at entry+0x10, cap at entry+0x14); "
            "copy value array into output via 0x144af5a90; require [this+0x340] == this."
        ),
    },
    {
        "name": "BCS_DrinkerStatusComponent::Drink (LastDrink update body)",
        "va": "0x144da9b50",
        "exec_thunk": "0x144cf70e0",
        "native_wrapper": "0x144da9a40",
        "group": "drink",
        "confidence": "high",
        "role": "Appends the incoming drink pointers to the per-player LastDrink TArray (cumulative until Reset).",
        "abi": "called from wrapper 0x144da9a40 at 0x144da9b0a; args: this (r15), &drinksArray, &effectArray, bool",
        "behavior": (
            "If incoming drinks count > 0: loop 8-byte drink pointers, accumulate/evaluate effect floats "
            "([elem+0x4c] * effect, clamp [-99,99], store to effect element; [elem+0x5c] accumulated into [elem+0x50]). "
            "Then if player valid: key = dword [player+0x37c]; entry = TMap::FindOrAdd(0x144da8d80) at this+0x138 "
            "(entry stride 0x20, value TArray at entry+8); if incoming count == 0 skip append; else "
            "0x14113f800 grows the array by incoming count and returns old count; 0x144af5a90 copies the "
            "incoming pointers to data + oldCount*8. Existing entries are preserved: Drink appends, never clears."
        ),
    },
    {
        "name": "BCS_DrinkerStatusComponent::Reset",
        "va": "0x144daae90",
        "exec_thunk": "0x144cf9f60",
        "group": "reset",
        "confidence": "high",
        "role": "Clears the per-player LastDrink map (+0x138) and resets component state bytes/fields.",
        "abi": "rcx=BCS_DrinkerStatusComponent* this; exec thunk jumps to native at 0x144cf9f75",
        "behavior": (
            "Sets [this+0x188]=1, zeros +0x124, +0x19c, word +0x120, and clears the TMap at +0x138 via "
            "0x144aed530 (clear storage) and 0x144ae9470 (free buckets)."
        ),
    },
    {
        "name": "SkillEligibilityPredicate_144dd00d0",
        "va": "0x144dd00d0",
        "group": "helper",
        "confidence": "medium",
        "role": "Shared eligibility predicate for replacement candidates/specials/hand slots; reads the skill's TSet/TMap at +0xa8..+0xf0.",
        "abi": "rcx=BCS_SkillItemDataAsset* skill; returns bool",
        "behavior": (
            "Partially decoded: checks set state at [+0xb0], entry bytes at [rcx+rdx] against 0, reads +0xf0 and "
            "returns true when entry byte == 1 (or bool flag +0x88 when count == 0). Treated as an opaque predicate in the model."
        ),
    },
]

FINDINGS = [
    "CONFIRMED: 0x144dcfe70 computes decayed draw weight as w = (float)max(baseWeight,0); if decay >= 1.0f or w <= 0 or copies == 0 return w; else w * powf(max(min(decay,1.0f),0.01f), (float)copies), where decay = skill->HandCountDrawDecay (+0x80) and copies = non-null hand elements whose SkillItemID (+0x34) equals the skill's SkillItemID.",
    "CONFIRMED: the base weight passed to 0x144dcfe70 by BCS_DrinkDataAsset::GetAdditionalSkillRandom (0x144dc3400) is the per-entry int Weight from AdditionalSkills (data +0x90, count +0x98, stride 16, +0 skill ptr / +8 Weight), clamped to max(Weight,0); RandomDrawRate (+0x7c) is NOT the draw weight.",
    "CONFIRMED: GetAdditionalSkillRandom selects with roll = (rand() & 0x7fff) * (1/32767f) * totalWeight, strict roll < cumulative over candidates with positive decayed weight (falls back to last positive-weight candidate); when totalWeight <= 0 and candidates exist it selects uniformly over all non-null candidates with idx = min(trunc((rand() & 0x7fff) * n * (1/32767f)), n-1).",
    "CONFIRMED: hand fill 0x144e0ffa0 runs n = clamp(dword +0x278 + dword +0x27c, 0, 5) passes while max(+0x234 + bonus +0x250, 0) - handCount > 0, recomputes decayed weights with 0x144dcfe70 before every pick from the current hand array, uses the same rand-weighted roll, creates the item with 0x144e0cbd0, and stops when total weight <= 0.",
    "CONFIRMED: hand replacement 0x144e082f0 uses RandomDrawRate (+0x7c) only as a signed > 0 inclusion gate (cmp dword [rbx+0x7c],0 / jle skip) together with byte +0xa1 != 0 and predicate 0x144dd00d0; candidates are deduped by SkillItemID; replacement picks uniformly from candidates (rand()&0x7fff * n * 1/32767f, clamped to n-1); replaced old slots are kept in a history trimmed to last 0x40.",
    "CONFIRMED: BCS_DrinkerStatusComponent::Drink (thunk 0x144cf70e0 -> wrapper 0x144da9a40 -> body 0x144da9b50) appends incoming drink pointers to the per-player LastDrink TArray in the TMap at component+0x138 keyed by player+0x37c (FindOrAdd 0x144da8d80; grow 0x14113f800; copy 0x144af5a90 to data + oldCount*8), preserving existing entries.",
    "CONFIRMED: BCS_DrinkerStatusComponent::Reset (thunk 0x144cf9f60 -> 0x144daae90) clears the entire LastDrink TMap at +0x138 (0x144aed530 + 0x144ae9470).",
    "CONFIRMED: Doping count comes from GetLastDrink().Drinks.Length (BP_SkillEffect_AddDrawCardByAlcoh_C); because GetLastDrink returns the cumulative per-player array and only Reset clears it, the count equals the number of glasses appended to LastDrink since the last Reset (across all Drink calls, including the current one) - not just the latest Drink call.",
    "CONFIRMED (data): all 12 extracted drinks carry AdditionalSkills = [(DA_SkillItemV2_0001, 70), (DA_SkillItemV2_0002, 20), (DA_SkillItemV2_0003, 10)]; 7 drinks carry AdditionalSpecialSkill; only DA_SkillItemV2_0002/0003 carry HandCountDrawDecay = 0.7; RandomDrawRate values are 70/20/10.",
]

UNRESOLVED = [
    "GetAdditionalSkillRandom context parameter (rdx): class not identified; it is resolved via virtual +0x170 -> weak ptr +0x228 -> 0x142f072e0(obj+0x100, resolved) and only its hand array at +0x300/+0x308 is read. Model takes the hand SkillItemID list directly.",
    "RandomDrawRate numeric-weight hypothesis rejected for the recovered paths: only the signed > 0 inclusion comparison at 0x144e0837c..0x144e08380 was found (plus candidate build gates on AdditionalSkills.Weight > 0); a whole-program dataflow audit of [+0x7c] was not performed (scan-based result, confidence high for recovered functions only).",
    "Exact UCRT powf rounding: model rounds Python double pow to float32; decay vectors use tolerance 1e-4 rather than bit-exact powf expectations.",
    "No Blueprint call site of BCS_DrinkerStatusComponent::Reset was found in the decoded p04 blueprint dump (4 GetLastDrink, 4 Drink, 1 WouldBustOnDrink references); reset cadence between rounds/sessions is inferred from the native Reset semantics only.",
    "0x144e0ffa0 SkillItemID -> item resolution through the TSet/TMap at +0x4c0 and 0x144e09fe0, and the 0x144e0b870 bonus hand-limit source, are summarized structurally but not fully decoded; they do not affect the recovered weight/pick arithmetic.",
    "0x144dd00d0 eligibility predicate decoded only at the byte/flag level (TSet/TMap state at skill+0xa8..+0xf0); modeled as an input flag.",
]


class PEImage:
    """Minimal PE32+ image reader mapping VAs to file offsets (stdlib only)."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.size = len(self.data)
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        if self.data[:2] != b"MZ":
            raise ValueError("not a PE file (MZ missing)")
        pe_off = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe_off:pe_off + 4] != b"PE\x00\x00":
            raise ValueError("PE signature missing")
        num_sections = struct.unpack_from("<H", self.data, pe_off + 6)[0]
        opt_size = struct.unpack_from("<H", self.data, pe_off + 20)[0]
        opt_off = pe_off + 24
        magic = struct.unpack_from("<H", self.data, opt_off)[0]
        if magic != 0x20B:
            raise ValueError("expected PE32+ optional header, got 0x%x" % magic)
        self.image_base = struct.unpack_from("<Q", self.data, opt_off + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt_off + 56)[0]
        sec_off = opt_off + opt_size
        self.sections = []
        for i in range(num_sections):
            o = sec_off + i * 40
            name = self.data[o:o + 8].rstrip(b"\x00").decode("ascii", "replace")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", self.data, o + 8)
            self.sections.append({
                "name": name, "vsize": vsize, "vaddr": vaddr,
                "rsize": rsize, "rptr": rptr,
            })

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        for s in self.sections:
            span = max(s["vsize"], s["rsize"])
            if s["vaddr"] <= rva < s["vaddr"] + span:
                off = s["rptr"] + (rva - s["vaddr"])
                if off >= len(self.data):
                    break
                return off
        raise ValueError("VA 0x%x not mapped to file data" % va)

    def read(self, va: int, n: int) -> bytes:
        off = self.va_to_off(va)
        if off + n > len(self.data):
            raise ValueError("read past EOF at VA 0x%x" % va)
        return self.data[off:off + n]

    def read_cstr(self, va: int) -> str:
        off = self.va_to_off(va)
        end = self.data.find(b"\x00", off)
        if end < 0:
            raise ValueError("unterminated string at VA 0x%x" % va)
        return self.data[off:end].decode("latin1")

    def read_wstr(self, va: int) -> str:
        off = self.va_to_off(va)
        raw = bytearray()
        while True:
            ch = self.data[off + len(raw):off + len(raw) + 2]
            if len(ch) < 2:
                raise ValueError("unterminated wide string at VA 0x%x" % va)
            if ch == b"\x00\x00":
                break
            raw += ch
            if len(raw) > 512:
                raise ValueError("wide string too long at VA 0x%x" % va)
        return raw.decode("utf-16le")


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Vector checks
# ---------------------------------------------------------------------------
def _run_hand_draw(inp):
    create = None
    if inp.get("create_returns_none"):
        def create(_cand):
            return None
    res = model.weighted_hand_draw(
        inp["candidates"], inp["hand"], tuple(inp["count_fields"]),
        int(inp["base_hand_limit"]), inp["rands"],
        bonus_hand_limit=int(inp.get("bonus_hand_limit", 0)),
        create=create,
    )
    return {
        "hand": res["hand"],
        "passes": res["passes"],
        "events": res["events"],
        "flag_41a": res["flag_41a"],
    }


def _run_replace(inp):
    res = model.replace_hand_slots(inp["skills"], inp["drinks"], inp["hand"], inp["rands"])
    return {
        "candidates": [c["name"] for c in res["candidates"]],
        "hand": [h["name"] if h is not None else None for h in res["hand"]],
        "replaced": [h["name"] for h in res["replaced"]],
        "events": res["events"],
        "flag_41a": res["flag_41a"],
    }


def _run_last_drink(inp):
    state = {}
    seq = []
    gets = {}
    for op in inp["ops"]:
        if op[0] == "append":
            model.last_drink_append(state, int(op[1]), list(op[2]))
        elif op[0] == "get":
            val = model.last_drink_get(state, int(op[1]))
            seq.append(val)
            gets["get_%d" % int(op[1])] = val
        elif op[0] == "reset":
            model.last_drink_reset(state)
        else:
            raise ValueError("unknown last_drink op %r" % (op,))
    if "seq" in inp["expect"]:
        return {"seq": seq}
    return gets


def _run_vector_case(case):
    kind = case["kind"]
    inp = case["input"]
    exp = case["expect"]
    if kind == "draw_weight":
        got = model.decayed_draw_weight(
            int(inp["base_weight"]), float(inp["hand_count_decay"]), int(inp["copies"]))
        tol = float(case.get("tolerance", 1e-4))
        return abs(got - exp) <= tol * max(1.0, abs(exp)), got
    if kind == "select_additional_skill_random":
        got = model.select_additional_skill_random(inp["entries"], inp["hand"], int(inp["rand"]))
        return got == exp, got
    if kind == "weighted_hand_draw":
        got = _run_hand_draw(inp)
        return got == exp, got
    if kind == "replace_hand_slots":
        got = _run_replace(inp)
        return got == exp, got
    if kind == "last_drink":
        got = _run_last_drink(inp)
        return got == exp, got
    if kind == "doping_count":
        got = [model.doping_draw_count(c) for c in inp["counts"]]
        return got == exp, got
    if kind == "doping_liver_item_id":
        got = [model.doping_liver_item_id(r) for r in inp["ranks"]]
        return got == exp, got
    if kind == "random_draw_rate_gate":
        got = model.random_draw_rate_gate(
            int(inp["random_draw_rate"]), bool(inp["flag_a1"]), bool(inp["eligible"]))
        return got == exp, got
    raise ValueError("unknown vector kind %r" % (kind,))


def run_vector_checks():
    doc = _load_json(VECTORS_PATH)
    cases = doc["cases"]
    failures = []
    for case in cases:
        try:
            ok, got = _run_vector_case(case)
        except Exception as exc:
            failures.append("%s: exception %r" % (case["id"], exc))
            continue
        if not ok:
            failures.append("%s: got %r expect %r" % (case["id"], got, case["expect"]))
    return len(cases), failures


# ---------------------------------------------------------------------------
# Cross-model and extracted-data checks
# ---------------------------------------------------------------------------
EXPECTED_SKILLS = {
    "DA_SkillItemV2_0001": (1, 70, None),
    "DA_SkillItemV2_0002": (2, 20, 0.7),
    "DA_SkillItemV2_0003": (3, 10, 0.7),
}
EXPECTED_DRINK_WEIGHTS = [
    ("DA_SkillItemV2_0001", 70),
    ("DA_SkillItemV2_0002", 20),
    ("DA_SkillItemV2_0003", 10),
]


def run_cross_model_checks():
    failures = []
    count = 0
    try:
        import bar_rule_model as owner
    except Exception as exc:
        return 1, ["import bar_rule_model failed: %r" % (exc,)]

    for rank in range(-3, 9):
        count += 1
        got = model.doping_liver_item_id(rank)
        exp = owner.doping_liver_item_id(rank)
        if got != exp:
            failures.append("doping_liver_item_id(%d): %r != owner %r" % (rank, got, exp))
    for n in range(-3, 9):
        count += 1
        got = model.doping_draw_count(n)
        exp = owner.doping_draw_count(n)
        if got != exp:
            failures.append("doping_draw_count(%d): %r != owner %r" % (n, got, exp))

    vec = _load_json(BAR_VECTORS_PATH)
    for case in vec["cases"]:
        if case.get("unit") != "U08":
            continue
        count += 1
        fn = getattr(owner, case.get("fn", ""), None)
        if fn is None:
            failures.append("%s: missing owner function %s" % (case["id"], case.get("fn")))
            continue
        got = fn(*case["args"])
        if got != case["expect"]:
            failures.append("%s: owner %s%r got %r expect %r"
                            % (case["id"], case["fn"], tuple(case["args"]), got, case["expect"]))

    skills = {a["name"]: a["properties"] for a in _load_json(DATA_DIR / "skill_items.json")["assets"]}
    drinks = _load_json(DATA_DIR / "drinks.json")["assets"]

    for name, (sid, rdr, decay) in EXPECTED_SKILLS.items():
        count += 1
        props = skills.get(name)
        if props is None:
            failures.append("data: missing %s" % name)
            continue
        if int(props.get("SkillItemID", -1)) != sid or int(props.get("RandomDrawRate", -1)) != rdr:
            failures.append("data: %s id/rdr mismatch: id=%r rdr=%r"
                            % (name, props.get("SkillItemID"), props.get("RandomDrawRate")))
        if decay is None:
            if "HandCountDrawDecay" in props:
                failures.append("data: %s unexpected HandCountDrawDecay %r"
                                % (name, props.get("HandCountDrawDecay")))
        elif abs(float(props.get("HandCountDrawDecay", -1.0)) - decay) > 1e-9:
            failures.append("data: %s decay mismatch %r" % (name, props.get("HandCountDrawDecay")))

    count += 1
    if len(drinks) != 12:
        failures.append("data: expected 12 drinks, got %d" % len(drinks))
    special = 0
    for d in drinks:
        p = d["properties"]
        if p.get("AdditionalSpecialSkill"):
            special += 1
        pairs = [(x["Skill"]["asset"].split("/")[-1], int(x["Weight"]))
                 for x in p.get("AdditionalSkills", [])]
        if pairs != EXPECTED_DRINK_WEIGHTS:
            failures.append("data: %s AdditionalSkills %r" % (d["name"], pairs))
    count += 1
    if special != 7:
        failures.append("data: expected 7 drinks with AdditionalSpecialSkill, got %d" % special)

    # End-to-end data-driven selection using extracted weights.
    count += 1
    entries = []
    for name, weight in EXPECTED_DRINK_WEIGHTS:
        sid, _rdr, decay = EXPECTED_SKILLS[name]
        entries.append({
            "name": name, "skill_item_id": sid, "weight": weight,
            "hand_count_decay": 1.0 if decay is None else decay,
        })
    got0 = model.select_additional_skill_random(entries, [], 0)
    got1 = model.select_additional_skill_random(entries, [], 32767)
    got2 = model.select_additional_skill_random(entries, [2, 2], 0)
    w2 = model.decayed_draw_weight(20, 0.7, 2)
    if got0 != "DA_SkillItemV2_0001" or got1 != "DA_SkillItemV2_0003" or got2 != "DA_SkillItemV2_0001":
        failures.append("e2e selection endpoints: %r %r %r" % (got0, got1, got2))
    if abs(w2 - 9.8) > 1e-4:
        failures.append("e2e decayed weight 0002 copies=2: %r" % (w2,))
    return count, failures


# ---------------------------------------------------------------------------
# Evidence structure checks
# ---------------------------------------------------------------------------
def compute_data_crosscheck():
    skills = {a["name"]: a["properties"] for a in _load_json(DATA_DIR / "skill_items.json")["assets"]}
    drinks = _load_json(DATA_DIR / "drinks.json")["assets"]
    out = {
        "skill_items": {},
        "drink_count": len(drinks),
        "drinks_with_special": sum(1 for d in drinks if d["properties"].get("AdditionalSpecialSkill")),
        "drink_additional_skills": [],
        "same_additional_skills_on_all_drinks": True,
    }
    for name in sorted(EXPECTED_SKILLS):
        p = skills[name]
        out["skill_items"][name] = {
            "SkillItemID": p.get("SkillItemID"),
            "RandomDrawRate": p.get("RandomDrawRate"),
            "HandCountDrawDecay": p.get("HandCountDrawDecay"),
        }
    first_pairs = None
    for d in drinks:
        pairs = [[x["Skill"]["asset"].split("/")[-1], int(x["Weight"])]
                 for x in d["properties"].get("AdditionalSkills", [])]
        if first_pairs is None:
            first_pairs = pairs
            out["drink_additional_skills"] = [
                {"skill": s, "Weight": w} for s, w in pairs
            ]
        elif pairs != first_pairs:
            out["same_additional_skills_on_all_drinks"] = False
    return out


def verify_evidence_structure(ev):
    if ev.get("schema") != EVIDENCE_SCHEMA:
        raise AssertionError("schema mismatch: %r" % ev.get("schema"))
    if ev.get("task") != "p15" or ev.get("agent") != 24:
        raise AssertionError("task/agent mismatch")
    binary = ev.get("binary", {})
    if binary.get("sha256") != model.EXE_SHA256:
        raise AssertionError("binary sha256 mismatch in evidence")
    if int(binary.get("size", 0)) != model.EXE_SIZE:
        raise AssertionError("binary size mismatch in evidence")
    if int(binary.get("image_base", "0"), 16) != EXPECTED_IMAGE_BASE:
        raise AssertionError("binary image base mismatch in evidence")
    if "functions" not in ev or "code_edges" not in ev or "constants" not in ev:
        raise AssertionError("evidence missing function/edge/constant blocks")
    collected = []
    for f in ev["functions"]:
        collected.extend(f.get("instructions", []))
    if len(collected) != len(SPEC["instructions"]):
        raise AssertionError("instruction count mismatch: %d != %d"
                             % (len(collected), len(SPEC["instructions"])))
    for got, exp in zip(collected, SPEC["instructions"]):
        for key in ("group", "va", "size", "hex", "disasm", "note"):
            if got.get(key) != exp.get(key):
                raise AssertionError("instruction %s field %s mismatch" % (exp["va"], key))
    if ev["code_edges"] != SPEC["edges"]:
        raise AssertionError("code_edges block differs from embedded SPEC")
    if ev["constants"] != SPEC["constants"]:
        raise AssertionError("constants block differs from embedded SPEC")
    if ev.get("reflection_tables") != SPEC["tables"]:
        raise AssertionError("reflection_tables block differs from embedded SPEC")
    if ev.get("class_strings") != SPEC["strings"]:
        raise AssertionError("class_strings block differs from embedded SPEC")

    funcs = ev.get("functions")
    if not isinstance(funcs, list) or len(funcs) != len(FUNCTION_META):
        raise AssertionError("functions list missing or wrong length")
    expected_groups = {m["group"] for m in FUNCTION_META}
    got_groups = {f.get("group") for f in funcs}
    if got_groups != expected_groups:
        raise AssertionError("function groups mismatch: %r" % (got_groups,))
    for meta, f in zip(FUNCTION_META, funcs):
        for key in ("name", "va", "group", "confidence", "role", "behavior"):
            if f.get(key) != meta.get(key):
                raise AssertionError("function %s metadata field %s mismatch" % (meta["name"], key))
        group = meta["group"]
        exp_ins = [i for i in SPEC["instructions"] if i["group"] == group]
        if f.get("instructions") != exp_ins:
            raise AssertionError("function %s instruction list mismatch" % meta["name"])
    if ev.get("findings") != FINDINGS:
        raise AssertionError("findings block mismatch")
    if ev.get("unresolved") != UNRESOLVED:
        raise AssertionError("unresolved block mismatch")
    dc = ev.get("data_crosscheck")
    if dc != compute_data_crosscheck():
        raise AssertionError("data_crosscheck mismatch")
    if dc.get("drink_count") != 12 or dc.get("drinks_with_special") != 7:
        raise AssertionError("data_crosscheck drink counts mismatch")
    if not dc.get("same_additional_skills_on_all_drinks"):
        raise AssertionError("drink AdditionalSkills not uniform")
    vec_doc = ev.get("vectors", {})
    actual_cases = len(_load_json(VECTORS_PATH)["cases"])
    if int(vec_doc.get("count", -1)) != actual_cases:
        raise AssertionError("evidence vector count %r != vectors file %d"
                             % (vec_doc.get("count"), actual_cases))
    return True


def verify_evidence_exe(ev, pe):
    counts = {"instructions": 0, "edges": 0, "constants": 0,
              "tables": 0, "table_entries": 0, "strings": 0}
    for f in ev["functions"]:
        for ins in f["instructions"]:
            va = int(ins["va"], 16)
            raw = pe.read(va, int(ins["size"]))
            if raw.hex() != ins["hex"]:
                raise AssertionError("instruction bytes mismatch at %s: %s != %s"
                                     % (ins["va"], raw.hex(), ins["hex"]))
            counts["instructions"] += 1
    for edge in ev["code_edges"]:
        va = int(edge["va"], 16)
        raw = pe.read(va, int(edge["size"]))
        if raw.hex() != edge["hex"]:
            raise AssertionError("edge bytes mismatch at %s" % edge["va"])
        counts["edges"] += 1
    for c in ev["constants"]:
        va = int(c["va"], 16)
        raw = pe.read(va, int(c["size"]))
        if raw.hex() != c["hex"]:
            raise AssertionError("constant bytes mismatch at %s (%s)"
                                 % (c["va"], c["name"]))
        counts["constants"] += 1
    for label, tbl in ev["reflection_tables"].items():
        tva = int(tbl["table_va"], 16)
        if tva + int(tbl["entry_count"]) * 16 != int(tbl["class_wide_string_va"], 16):
            raise AssertionError("%s table does not end at class wide string" % label)
        if pe.read_wstr(int(tbl["class_wide_string_va"], 16)) != tbl["class"]:
            raise AssertionError("%s class wide string mismatch" % label)
        for ent in tbl["entries"]:
            name_va, thunk = struct.unpack("<QQ", pe.read(tva + int(ent["index"]) * 16, 16))
            if name_va != int(ent["name_va"], 16) or thunk != int(ent["thunk"], 16):
                raise AssertionError("%s table entry %d pointer mismatch"
                                     % (label, ent["index"]))
            if pe.read_cstr(name_va) != ent["name"]:
                raise AssertionError("%s table entry %d name mismatch"
                                     % (label, ent["index"]))
            counts["table_entries"] += 1
        counts["tables"] += 1
    for s in ev["class_strings"]:
        va = int(s["va"], 16)
        raw = pe.read(va, len(s["text"]) * 2 + 2)
        if raw.hex() != s["hex"]:
            raise AssertionError("class string bytes mismatch at %s" % s["va"])
        if pe.read_wstr(va) != s["text"]:
            raise AssertionError("class string text mismatch at %s" % s["va"])
        counts["strings"] += 1
    return counts


# ---------------------------------------------------------------------------
# Evidence generation (requires capstone)
# ---------------------------------------------------------------------------
def build_evidence(exe_path: Path):
    try:
        import capstone  # type: ignore
    except Exception as exc:  # pragma: no cover - generation only
        raise SystemExit("--write-evidence requires capstone: %r" % (exc,))

    pe = PEImage(Path(exe_path))
    if pe.sha256 != model.EXE_SHA256 or pe.size != model.EXE_SIZE:
        raise SystemExit("shipping exe sha256/size mismatch: %s %d" % (pe.sha256, pe.size))
    if pe.image_base != EXPECTED_IMAGE_BASE:
        raise SystemExit("unexpected image base 0x%x" % pe.image_base)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    def check_disasm(va: int, size: int, hex_hex: str, text: str) -> None:
        code = pe.read(va, size + 16)
        got = list(md.disasm(code, va))
        if not got:
            raise AssertionError("capstone could not decode 0x%x" % va)
        ins = got[0]
        if ins.address != va or ins.size != size:
            raise AssertionError("instruction length mismatch at 0x%x: %d != %d"
                                 % (va, ins.size, size))
        hx = ins.bytes.hex()
        txt = ins.mnemonic + (" " + ins.op_str if ins.op_str else "")
        if hx != hex_hex or txt != text:
            raise AssertionError("capstone mismatch at 0x%x: %s %r != %s %r"
                                 % (va, hx, txt, hex_hex, text))

    for ins in SPEC["instructions"]:
        check_disasm(int(ins["va"], 16), int(ins["size"]), ins["hex"], ins["disasm"])
    for edge in SPEC["edges"]:
        check_disasm(int(edge["va"], 16), int(edge["size"]), edge["hex"], edge["disasm"])

    functions = []
    for meta in FUNCTION_META:
        entry = dict(meta)
        entry["instructions"] = [
            i for i in SPEC["instructions"] if i["group"] == meta["group"]
        ]
        functions.append(entry)

    vec_doc = _load_json(VECTORS_PATH)
    ev = {
        "schema": EVIDENCE_SCHEMA,
        "task": "p15",
        "agent": 24,
        "title": "U08 residual slice: draw-weight decay, draw selection, LastDrink/Doping scope",
        "scope": [
            "draw-weight decay formula (HandCountDrawDecay)",
            "BCS_DrinkDataAsset::GetAdditionalSkillRandom weighting and selection",
            "weighted hand fill 0x144e0ffa0 and hand replacement 0x144e082f0 (RandomDrawRate role)",
            "BCS_DrinkerStatusComponent LastDrink append/reset scope and Doping count",
        ],
        "binary": {
            "relative_path": model.EXE_RELATIVE_PATH,
            "size": pe.size,
            "sha256": pe.sha256,
            "image_base": hex(pe.image_base),
            "size_of_image": pe.size_of_image,
        },
        "tooling": {
            "generator": "tools/gameplay/p15_agent24_u08_probe.py --write-evidence",
            "disassembler": "capstone %s (CS_ARCH_X86, CS_MODE_64)" % capstone.__version__,
        },
        "constants": SPEC["constants"],
        "functions": functions,
        "code_edges": SPEC["edges"],
        "reflection_tables": SPEC["tables"],
        "class_strings": SPEC["strings"],
        "data_crosscheck": compute_data_crosscheck(),
        "vectors": {
            "path": "analysis/gameplay/p15_agent24_u08_vectors.json",
            "count": len(vec_doc["cases"]),
            "by_kind": _count_kinds(vec_doc["cases"]),
        },
        "findings": FINDINGS,
        "unresolved": UNRESOLVED,
    }
    verify_evidence_structure(ev)
    counts = verify_evidence_exe(ev, pe)
    EVIDENCE_PATH.write_text(json.dumps(ev, indent=2) + "\n", encoding="utf-8")
    print("wrote %s (%d instructions, %d edges, %d constants, %d table entries, %d strings)"
          % (EVIDENCE_PATH, counts["instructions"], counts["edges"],
             counts["constants"], counts["table_entries"], counts["strings"]))
    return ev


def _count_kinds(cases):
    out = {}
    for case in cases:
        out[case["kind"]] = out.get(case["kind"], 0) + 1
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="run offline checks (default)")
    ap.add_argument("--exe", help="shipping exe path; verify all exe-derived evidence bytes")
    ap.add_argument("--write-evidence", action="store_true",
                    help="regenerate the evidence JSON using --exe (requires capstone)")
    args = ap.parse_args(argv)

    if args.write_evidence:
        if not args.exe:
            raise SystemExit("--write-evidence requires --exe")
        build_evidence(Path(args.exe))
        return 0

    ok = True

    def report(name, count, failures):
        nonlocal ok
        if failures:
            ok = False
            print("[FAIL] %s: %d/%d failed" % (name, len(failures), count))
            for f in failures[:20]:
                print("       - %s" % f)
        else:
            print("[ok] %s: %d/%d passed" % (name, count, count))

    count, failures = run_vector_checks()
    report("helper U08 vectors (p15_agent24_draw_model)", count, failures)

    count, failures = run_cross_model_checks()
    report("owner/model cross-check + extracted data + U08 owner vectors", count, failures)

    if not EVIDENCE_PATH.exists():
        print("[FAIL] evidence missing: %s (run --write-evidence --exe <exe>)" % EVIDENCE_PATH)
        return 1
    ev = _load_json(EVIDENCE_PATH)
    try:
        verify_evidence_structure(ev)
        print("[ok] evidence structure + embedded spec + findings/unresolved")
    except Exception as exc:
        ok = False
        print("[FAIL] evidence structure: %s" % exc)

    if args.exe:
        try:
            pe = PEImage(Path(args.exe))
            if pe.sha256 != model.EXE_SHA256 or pe.size != model.EXE_SIZE:
                raise AssertionError("shipping exe sha256/size mismatch: %s %d"
                                     % (pe.sha256, pe.size))
            if pe.image_base != EXPECTED_IMAGE_BASE:
                raise AssertionError("unexpected image base 0x%x" % pe.image_base)
            counts = verify_evidence_exe(ev, pe)
            print("[ok] exe sha256/size/image-base: %s %d %s"
                  % (pe.sha256, pe.size, hex(pe.image_base)))
            print("[ok] exe byte checks: %(instructions)d instructions, %(edges)d edges, "
                  "%(constants)d constants, %(table_entries)d table entries, %(strings)d strings"
                  % counts)
        except Exception as exc:
            ok = False
            print("[FAIL] exe verification: %s" % exc)

    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
