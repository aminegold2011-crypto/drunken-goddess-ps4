"""Curated static metadata for the p43 Fam runtime dossier (local build KB)."""

SCHEMA = "dgps4.fam-functions.v1"
GENERATOR_VERSION = "1.0.0"
EXE_NAME = "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
SOURCE_POLICY = (
    "Derived static evidence only. The original Shipping executable is read locally from "
    "C:/dgps4-cache/original and is never committed. Every VA, byte anchor, vtable slot, "
    "direct-call site and data constant in this file is re-verified by "
    "tools/rev/fam_runtime_probe.py against the executable SHA-256 above."
)

CONFIDENCE_LEGEND = {
    "confirmed-static": (
        "Control flow, field offsets and constants fully decoded from the anchored x86-64 "
        "function(s) in the shipping executable and accepted by fam_runtime_probe.py."
    ),
    "partial-static": (
        "Entry, branches and key calls decoded; at least one downstream engine helper is "
        "identified by VA but its body was not fully decoded. Any such limit is listed in "
        "that record's blockers and in the top-level blockers list."
    ),
    "hypothesis": (
        "Semantic label inferred from usage or cooked data, not proven by an independent "
        "runtime trace. Never treat as a recovered implementation without checking the VA."
    ),
    "vector-derived": (
        "Expected input/output vector derived mathematically from the decoded pseudocode; "
        "the shipping function was not executed in isolation (no live UE5 harness)."
    ),
}

EVIDENCE_SCOPE = {
    "primary_disassembly": "Capstone 5.0.7 linear/recursive disassembly of PE32+ .text at image base 0x140000000.",
    "function_anchors": "Exact .pdata primary function extent (chained UNWIND_INFO merged) for pdata functions; entry-prefix bytes for leaf functions without .pdata.",
    "data_checks": "Raw executable bytes at cited .rdata/.data VAs.",
    "cooked_data_crossrefs": [
        "analysis/gameplay/fam_animations.json (dgps4.fam-animations.v1, generator 1.1.0, validation 604/604)",
        "analysis/gameplay/fam_runtime_manifest.json (dgps4.fam-runtime.v1)",
        "tools/gameplay/fam_b17_probe.py (133 checks, run live by the probe)",
        "analysis/gameplay/extracted/data/{fam_skills,game_levels,main_game_rule,skill_items,key_items}.json",
    ],
    "not_done": [
        "No live UE5 process, debugger breakpoint, or memory trace was run; behavior is static code evidence plus data cross-references.",
        "Blueprint/PaperZD/MediaPlayer engine bodies remain undecoded where listed in blockers; those are not guessed.",
        "Ghidra headless analysis was started as an optional second-opinion decompiler; see report for its status. No Ghidra output is required by this JSON.",
    ],
}

# Slot numbers are indices from the start of the vtable. Qword values are
# verified by fam_runtime_probe.py. `registration_va` is the UClass registration
# function, `thunk_va` is the ufunction exec thunk whose rel32 jump targets the
# constructor, and `constructor_va` writes the vtable pointer.
CLASSES = [
    {
        "name": "BCS_ChobiCommand",
        "parent": None,
        "registration_va": "0x144cbeda0",
        "thunk_va": "0x144cc9480",
        "constructor_va": "0x144d56330",
        "vtable_va": "0x14785dfa8",
        "verified_slots": {"21": "0x141452fb0", "84": "0x144486700", "85": "0x144d563a0", "92": "0x144d56700"},
        "notes": "Base script command vtable; slot84 is base Execute, slot85 base cleanup, slot92 base cancel/finish helper.",
    },
    {
        "name": "BCS_ChobiCommand_PlayFamTrickCutIn",
        "parent": "BCS_ChobiCommand",
        "registration_va": "0x144cd7f50",
        "thunk_va": "0x144cd8dd0",
        "constructor_va": "0x144d6c0e0",
        "vtable_va": "0x147873888",
        "verified_slots": {"21": "0x141452fb0", "84": "0x144d6c2b0", "85": "0x144d563a0", "92": "0x144d56700"},
        "notes": "Slot84 Execute = 0x144d6c2b0; command tree PlayFamTrickCutIn handler.",
    },
    {
        "name": "BCS_ChobiCommand_PreloadFamTrickCutIn",
        "parent": "BCS_ChobiCommand",
        "registration_va": "0x144cd7d90",
        "thunk_va": "0x144cd8e90",
        "constructor_va": "0x144d6c8b0",
        "vtable_va": "0x147875ef0",
        "verified_slots": {"21": "0x141452fb0", "84": "0x144d6c8e0", "85": "0x144d563a0", "92": "0x144d56700"},
        "notes": "Slot84 Execute = 0x144d6c8e0; preloads cut-in payload for the pending selected skill pair.",
    },
    {
        "name": "BCS_ChobiCommand_PlayFamAnim",
        "parent": "BCS_ChobiCommand",
        "registration_va": "0x144cd6730",
        "thunk_va": "0x144cd8d90",
        "constructor_va": "0x144d6a120",
        "vtable_va": "0x147872b68",
        "verified_slots": {
            "21": "0x141452fb0", "84": "0x144d6a3b0", "85": "0x144d6a180",
            "92": "0x144d6a6e0", "93": "0x144479830", "94": "0x144479830",
            "96": "0x144cdbb40", "98": "0x144cdbd60",
        },
        "notes": "Slot84 Execute = 0x144d6a3b0; slot96 = HandleFinished 0x144cdbb40; slot98 = HandlePlayed 0x144cdbd60. Slot95 holds non-code data pointer 0x14755d6b8 (ASCII 'HandleFinished' name string), not a code slot.",
    },
    {
        "name": "BCS_ChobiCommand_PlayFamAnimNoVoice",
        "parent": "BCS_ChobiCommand_PlayFamAnim",
        "registration_va": "0x144cd7400",
        "thunk_va": "0x144cd8db0",
        "constructor_va": "0x144d6b7c0",
        "vtable_va": "0x147872ec0",
        "verified_slots": {
            "21": "0x141452fb0", "84": "0x144d6a3b0", "85": "0x144d6a180",
            "92": "0x144d6a6e0", "93": "0x144d6b8f0", "94": "0x144d6b940",
            "95": "0x144cd9a70",
        },
        "notes": "Inherits Execute/cancel/slot92; overrides slot93 voice-flag hook, slot94 setup, slot95 destructor.",
    },
    {
        "name": "BCS_ChobiCommand_PlayFamAnimKeepCamera",
        "parent": "BCS_ChobiCommand_PlayFamAnim",
        "registration_va": "0x144cd75c0",
        "thunk_va": "0x144cd8da0",
        "constructor_va": "0x144d6a900",
        "vtable_va": "0x1478731b8",
        "verified_slots": {
            "21": "0x144d6aba0", "84": "0x144d6a3b0", "85": "0x144d6a980",
            "92": "0x144d6b130", "93": "0x144d6ad30", "94": "0x144d6b940",
            "96": "0x144cdbb80",
        },
        "notes": "Slot21 cancels/delegates KeepCameraProxy cleanup; slot96 = HandleKeepCameraProxyFinished 0x144cdbb80. Slot95 holds non-code data pointer 0x14786c650 (ASCII 'HandleKeepCamera' name string), not a code slot.",
    },
    {
        "name": "BCS_ChobiCommand_PreloadFamAnim",
        "parent": "BCS_ChobiCommand",
        "registration_va": "0x144cd7a90",
        "thunk_va": "0x144cd8e80",
        "constructor_va": "0x144d6c580",
        "vtable_va": "0x147875bb0",
        "verified_slots": {
            "21": "0x141452fb0", "84": "0x144d6c720", "85": "0x144d6c5d0",
            "92": "0x144d6c870", "94": "0x144cdbcb0",
        },
        "notes": "Slot84 Execute = 0x144d6c720; slot85 cancel = 0x144d6c5d0; slot92 deferred cleanup = 0x144d6c870; HandleOpened = 0x144cdbcb0.",
    },
    {
        "name": "BCS_ChobiCommand_PlayFamFlipbook",
        "parent": "BCS_ChobiCommand",
        "registration_va": "0x144cd7cb0",
        "thunk_va": "0x144cd8dc0",
        "constructor_va": "0x144d6bda0",
        "vtable_va": "0x147873558",
        "verified_slots": {"21": "0x141452fb0", "84": "0x144d6bde0", "85": "0x144d563a0", "92": "0x144d56700"},
        "notes": "Slot84 Execute = 0x144d6bde0; resolves up to two UPaperFlipbook refs and forwards to player helper 0x144cf5940.",
    },
    {
        "name": "BCS_ChobiCommand_PlayFullscreenMovie",
        "parent": "BCS_ChobiCommand",
        "registration_va": "0x144cd84d0",
        "thunk_va": "0x144cd8df0",
        "constructor_va": "0x144d80f90",
        "vtable_va": "0x147873ef0",
        "verified_slots": {"21": "0x141452fb0", "84": "0x144d812a0", "85": "0x144d80ff0", "92": "0x144d81590"},
        "notes": "Slot84 Execute = 0x144d812a0; this is the command used in the cut-in ThenCommands branch for T_FAM_RULE_CUTIN.",
    },
]

# Exact bytes at fixed VAs in .rdata/.data. `hex` is verified directly by the
# builder and probe; all constants are re-hashed in the emitted JSON.
CONSTANTS = [
    {"name": "float_one", "va": "0x146926338", "size": 4, "hex": "0000803f", "value": "1.0f", "role": "Weight default / CostAdjust sanitized fallback / famTable defaults."},
    {"name": "float_two", "va": "0x146952df8", "size": 4, "hex": "00000040", "value": "2.0f", "role": "WeightScaling mode 2 return when 2*cur >= max."},
    {"name": "float_0_02", "va": "0x146a81350", "size": 4, "hex": "0ad7a33c", "value": "0.02f", "role": "Threshold percent scaling in skill threshold evaluator (0x144dcfc10)."},
    {"name": "float_minus_0_5", "va": "0x146926430", "size": 4, "hex": "000000bf", "value": "-0.5f", "role": "Threshold/rank and CostAdjust rounding helper constant."},
    {"name": "double_0_5", "va": "0x146926380", "size": 8, "hex": "000000000000e03f", "value": "0.5", "role": "Half-unit bias in integer doubling/floor patterns (e.g. GetCurrentFamAlcoholMax)."},
    {"name": "double_int_max", "va": "0x14695a190", "size": 8, "hex": "0000c0ffffffdf41", "value": "2147483647.0", "role": "CostAdjust result upper bound."},
    {"name": "float_minus_1", "va": "0x14693de90", "size": 4, "hex": "000080bf", "value": "-1.0f", "role": "Script delay helper default/parameter constant."},
    {"name": "default_fam_table_object", "va": "0x14874f600", "size": 256, "role": "Static default FamTable object returned by 0x144de61c0 when no live table is available."},
]

DATA_LAYOUTS = [
    {
        "struct": "FBCS_FamWeightTableEntry (in FamTable)",
        "stride": "0x30",
        "evidence": "0x144de6270 / 0x144de5f80 array iteration; stride shl 4 + *2; field at +0x28",
        "fields": [
            {"offset": "0x00", "type": "soft/object ref", "meaning": "Skill item key compared by 0x1414c51d0 (soft path) or resolved object 0x144de6070", "confidence": "confirmed-static"},
            {"offset": "0x28", "type": "float", "meaning": "Per-item FamTable weight multiplier; non-finite or <0 falls back to 1.0f", "confidence": "confirmed-static"},
        ],
    },
    {
        "struct": "FBCS_FamMembershipEntry (in FamTable +0x10 array)",
        "stride": "0x28",
        "evidence": "0x144de6360 iteration (lea rcx,[rax+rax*4]; *8 = 0x28), count at FamTable+0x18",
        "fields": [
            {"offset": "0x00", "type": "soft/object ref", "meaning": "Allowed skill item key matched by soft compare or resolved pointer", "confidence": "confirmed-static"},
        ],
    },
    {
        "struct": "BCS_PlayerProgressSubsystem (fields used by Fam runtime)",
        "evidence": "0x144e0c060 init + callers below; offsets are object-relative decimal-hex",
        "fields": [
            {"offset": "0x98", "type": "delegate/signal target base", "meaning": "Passed as rcx+0x98 to 0x142302eb0 when gauge changes (gauge, max payload)", "confidence": "confirmed-static"},
            {"offset": "0xb0", "type": "player actor pointer", "meaning": "Player character checked by MaxDownUnlessStronger / IsFamOverkill", "confidence": "confirmed-static"},
            {"offset": "0xb8", "type": "player actor/status owner pointer", "meaning": "Passed to skill effect/rank context; [this+0xb8]+0x340 is DrinkerStatus", "confidence": "confirmed-static"},
            {"offset": "0x118", "type": "TArray<soft GameLevelDataAsset> (stride 0x28)", "meaning": "GameLevelDatas array used by 0x144e0aec0; element payload pointer read at +8", "confidence": "confirmed-static"},
            {"offset": "0x19c", "type": "int32", "meaning": "Current fam table level / state count compared in 0x144e0b900 guard", "confidence": "confirmed-static"},
            {"offset": "0x1dc", "type": "int32", "meaning": "Comparison value for alternate branch in 0x144e0b900", "confidence": "confirmed-static"},
            {"offset": "0x1e0", "type": "int32", "meaning": "Flag/index used with [0x274]+1 == [0x1dc] branch; exact gameplay meaning unconfirmed", "confidence": "hypothesis"},
            {"offset": "0x274", "type": "int32", "meaning": "Zero-based level/round index; +1 used as 1-based index in 0x144e0add0/0x144e0a880/0x144df0df0", "confidence": "confirmed-static"},
            {"offset": "0x2d0", "type": "pointer", "meaning": "Current GameLevelDataAsset/state object; +0x1f8 gauge max, +0xec overkill threshold, +0x120 count.", "confidence": "confirmed-static"},
            {"offset": "0x338", "type": "TMap<int skillID,int rank>", "meaning": "Rank map read by 0x144e0b7f0: hash at +0x340, bucket ptr +0x378, count +0x380; entries 16B {key,rank}", "confidence": "confirmed-static"},
            {"offset": "0x37c", "type": "int32", "meaning": "Session/turn key; change resets cost/selection caches at 0x144df1400", "confidence": "confirmed-static"},
            {"offset": "0x39c", "type": "float", "meaning": "Base cost multiplier passed as xmm1 to CostAdjust", "confidence": "confirmed-static"},
            {"offset": "0x460", "type": "delegate", "meaning": "Checked active by 0x141505fd0 before OnBartenderDrinkedForBlessing processes drinks", "confidence": "confirmed-static"},
            {"offset": "0x4e8", "type": "object/arg passed to MaxDownUnlessStronger", "meaning": "Second argument to 0x144deb260 from Femme hook; exact class not name-resolved", "confidence": "confirmed-static"},
            {"offset": "0x4f4", "type": "delegate", "meaning": "Checked active by 0x141505fd0 in Femme hooks", "confidence": "confirmed-static"},
            {"offset": "0x500", "type": "int32", "meaning": "Femme counter incremented when dl=true (hook1/hook2 path)", "confidence": "confirmed-static"},
            {"offset": "0x504", "type": "int32", "meaning": "Femme counter incremented when dl=false", "confidence": "confirmed-static"},
            {"offset": "0x508", "type": "byte", "meaning": "Femme mark set when dl=true path runs", "confidence": "confirmed-static"},
            {"offset": "0x509", "type": "byte", "meaning": "Femme mark set when dl=false path runs", "confidence": "confirmed-static"},
            {"offset": "0x50a", "type": "byte", "meaning": "Femme both-marks condition satisfied (set to 1 when +0x500 <= +0x504)", "confidence": "confirmed-static"},
            {"offset": "0x630", "type": "int32", "meaning": "Current Fam rule gauge; getter 0x144df1650", "confidence": "confirmed-static"},
            {"offset": "0x634", "type": "int32", "meaning": "Gauge overflow accumulator carried across AddFamRuleGauge calls", "confidence": "confirmed-static"},
            {"offset": "0x638", "type": "int32", "meaning": "Per-drink gauge gain; default 1 when 0", "confidence": "confirmed-static"},
            {"offset": "0x63c", "type": "delegate/array", "meaning": "Per-drink gauge hook delegate read by OnBartenderDrinkedForFamRuleGauge", "confidence": "confirmed-static"},
            {"offset": "0x644", "type": "int32", "meaning": "Cumulative max-down amount added by MaxDownUnlessStronger", "confidence": "confirmed-static"},
            {"offset": "0x674", "type": "int32", "meaning": "Last [0x37c] key seen by GetFamRuleChangeCost cache", "confidence": "confirmed-static"},
            {"offset": "0x678", "type": "int32", "meaning": "Reroll/change counter incremented by PayFamRuleChangeCost; fallback cost uses max(0,count)+1", "confidence": "confirmed-static"},
            {"offset": "0x680", "type": "ObjectPtr", "meaning": "Pending/promoted primary skill item", "confidence": "confirmed-static"},
            {"offset": "0x688", "type": "ObjectPtr", "meaning": "Pending/promoted partner skill item", "confidence": "confirmed-static"},
            {"offset": "0x690", "type": "byte", "meaning": "Promoted combo-selected flag (from Selector outBool)", "confidence": "confirmed-static"},
            {"offset": "0x694", "type": "int32", "meaning": "Promoted selected index (-1 when none)", "confidence": "confirmed-static"},
            {"offset": "0x698", "type": "ObjectPtr", "meaning": "Cached selection primary before promotion", "confidence": "confirmed-static"},
            {"offset": "0x6a0", "type": "ObjectPtr", "meaning": "Cached selection partner before promotion", "confidence": "confirmed-static"},
            {"offset": "0x6a8", "type": "byte", "meaning": "Cached selection outBool before promotion", "confidence": "confirmed-static"},
            {"offset": "0x6ac", "type": "int32", "meaning": "Cached selection index before promotion (-1 when none)", "confidence": "confirmed-static"},
            {"offset": "0x6b0", "type": "byte", "meaning": "Cached selection valid flag, set by PayFamRuleChangeCost, cleared by ApplyFamSkillCombo", "confidence": "confirmed-static"},
            {"offset": "0x6b4", "type": "int32", "meaning": "Session key captured with cached selection (cleared to -1)", "confidence": "confirmed-static"},
            {"offset": "0x6b8", "type": "weak pointer", "meaning": "Last primary item observed in fallback cost branch; +0x6c0 validity byte", "confidence": "confirmed-static"},
        ],
    },
    {
        "struct": "BCS_GameLevelDataAsset (fields used by Fam runtime)",
        "fields": [
            {"offset": "0x30", "type": "array pointer", "meaning": "Round entries, 16-byte stride: +0 InternalLevel?, +4 FamTableLevel, +8 FamAlcoholMax, +0xc combo/reroll count", "confidence": "confirmed-static"},
            {"offset": "0x38", "type": "int32", "meaning": "Round entry count; 0 selects static default entry 0x14793b880", "confidence": "confirmed-static"},
            {"offset": "0x50", "type": "int32", "meaning": "Default combo/reroll count when entry+0xc <= 0 (used by 0x144de6ab0)", "confidence": "confirmed-static"},
            {"offset": "0xec", "type": "int32", "meaning": "Overkill threshold default 10 (minimum 1) read by IsFamOverkill", "confidence": "confirmed-static"},
            {"offset": "0x138", "type": "array pointer", "meaning": "FamSkillItems entries stride 0x38; +0 soft SkillItem, +0x28 float Weight, +0x2c byte WeightScaling, +0x30 int ChangeCost", "confidence": "confirmed-static"},
            {"offset": "0x140", "type": "int32", "meaning": "FamSkillItems count", "confidence": "confirmed-static"},
            {"offset": "0x148", "type": "float", "meaning": "Combo chance multiplier (clamped 0..1) in SelectorInner", "confidence": "confirmed-static"},
            {"offset": "0x14c", "type": "int32", "meaning": "Random-pair cost percent factor (min((idxA+idxB)*value*0.01, double int max))", "confidence": "confirmed-static"},
            {"offset": "0x150", "type": "array pointer", "meaning": "FamSkillCombos entries stride 0x68: +0 bRandomPair byte, +8 primary ref, +0x30 partner ref, +0x58 Weight float, +0x5c WeightScaling byte, +0x60 ChangeCost int", "confidence": "confirmed-static"},
            {"offset": "0x158", "type": "int32", "meaning": "FamSkillCombos count; 0 disables combo selection branch", "confidence": "confirmed-static"},
            {"offset": "0x1c0", "type": "array pointer", "meaning": "Fallback FamSkillItemDataAsset soft refs stride 0x28; count +0x1c8", "confidence": "confirmed-static"},
            {"offset": "0x1c8", "type": "int32", "meaning": "Fallback skill ref count", "confidence": "confirmed-static"},
            {"offset": "0x1f8", "type": "int32", "meaning": "Gauge max; default 3 when absent, clamped min 1", "confidence": "confirmed-static"},
        ],
    },
    {
        "struct": "BCS_FamSkillItemDataAsset (fields used by Fam runtime)",
        "fields": [
            {"offset": "0x30", "type": "bool/byte", "meaning": "bIsEnabled; selector requires non-zero", "confidence": "confirmed-static"},
            {"offset": "0x34", "type": "int32", "meaning": "SkillItemID; key for progress rank map and drink matching in eligibility context", "confidence": "confirmed-static"},
            {"offset": "0x48", "type": "byte", "meaning": "FamTrickCategory byte read by pair combiner 0x144dce340", "confidence": "confirmed-static"},
            {"offset": "0x84", "type": "int32", "meaning": "Default rank cost threshold value (when +0x98==0)", "confidence": "confirmed-static"},
            {"offset": "0x88", "type": "byte", "meaning": "Percent flag for default threshold; scales by maxAlcohol*0.02*value", "confidence": "confirmed-static"},
            {"offset": "0x90", "type": "int32[4]", "meaning": "Per-rank threshold array pointer/values; count +0x98", "confidence": "confirmed-static"},
            {"offset": "0x98", "type": "int32", "meaning": "Threshold array count; nonzero selects array path", "confidence": "confirmed-static"},
            {"offset": "0xa0", "type": "byte", "meaning": "When 1, add maxAlcohol to each array threshold", "confidence": "confirmed-static"},
            {"offset": "0xa8", "type": "array pointer", "meaning": "Skill effect entries stride 0xa8; +0 key byte, +8 payload 0x98B, +0xa0 next int, map metadata +0xe0..+0xf0", "confidence": "confirmed-static"},
            {"offset": "0xb0", "type": "int32", "meaning": "Skill effect entry count (hash at +0xdc)", "confidence": "confirmed-static"},
            {"offset": "0x2c8", "type": "TMap", "meaning": "GAS retained-skill-effect map/state keyed during effect application", "confidence": "confirmed-static"},
            {"offset": "0x134", "type": "byte", "meaning": "Minimum required distinct unlocked drinks (eligibility inner count check uses item+0x138? see eligibility record)", "confidence": "hypothesis"},
            {"offset": "0x138", "type": "int32", "meaning": "Required unlocked drink count for eligibility", "confidence": "confirmed-static"},
            {"offset": "0x140", "type": "array pointer", "meaning": "Required drink soft refs stride 0x28; count +0x148", "confidence": "confirmed-static"},
            {"offset": "0x148", "type": "int32", "meaning": "Required drink ref count", "confidence": "confirmed-static"},
            {"offset": "0x150", "type": "int32", "meaning": "Alcohol-percent threshold compared with cur*100 >= threshold*max", "confidence": "confirmed-static"},
            {"offset": "0x154", "type": "byte", "meaning": "EBCS_FamTrickCategory (0..3) read by cut-in category combiner", "confidence": "confirmed-static"},
        ],
    },
    {
        "struct": "BCS_FamTrickCutInDataAsset",
        "fields": [
            {"offset": "0x28", "type": "array entries", "meaning": "Lookup entries stride 0x38: +0 key byte (EBCS_FamTrickCutIn), +8..+0x20 16-byte soft path copied via 0x144c88440, +0x30 next int; hash metadata +0x60/+0x68/+0x70", "confidence": "confirmed-static"},
            {"offset": "0x78", "type": "float", "meaning": "Duration passed to subsystem play helper 0x144d58ca0", "confidence": "confirmed-static"},
        ],
    },
    {
        "struct": "BCS_ChobiFullscreenFlipbookSubsystem (cut-in playback state)",
        "fields": [
            {"offset": "0x38", "type": "callback array", "meaning": "Status callback entries 16B; count at +0x40, dispatched by 0x144d59680", "confidence": "confirmed-static"},
            {"offset": "0x4c", "type": "byte", "meaning": "Recursion guard during status dispatch", "confidence": "confirmed-static"},
            {"offset": "0x78", "type": "async handle", "meaning": "Active async preload/play handle canceled via 0x142ec7fe0/0x142ed7f40", "confidence": "confirmed-static"},
            {"offset": "0x88", "type": "preload object", "meaning": "Owned preload resource for current path (+0x98 string); released via 0x142ed7f40", "confidence": "confirmed-static"},
            {"offset": "0x118", "type": "int32", "meaning": "Playback counter/next id; incremented on media/flipbook play", "confidence": "confirmed-static"},
            {"offset": "0x11c", "type": "int32", "meaning": "Current request id", "confidence": "confirmed-static"},
            {"offset": "0x120", "type": "byte", "meaning": "Media playback active flag", "confidence": "confirmed-static"},
            {"offset": "0x121", "type": "byte", "meaning": "Flipbook fast-path playback active flag", "confidence": "confirmed-static"},
            {"offset": "0x122", "type": "byte", "meaning": "Disable playback flag: helper returns false immediately", "confidence": "confirmed-static"},
            {"offset": "0x50", "type": "weak world/camera refs", "meaning": "Bound flipbook world/camera/actor references set by 0x144d59260; cleared by 0x144d58710", "confidence": "confirmed-static"},
            {"offset": "0xfc", "type": "float x4", "meaning": "Timeline parameters passed to 0x144e566f0 and restored to 1.0f defaults on stop", "confidence": "confirmed-static"},
        ],
    },
    {
        "struct": "BCS_DrinkerStatus (at player/character +0x340)",
        "fields": [
            {"offset": "0x120", "type": "int32", "meaning": "Overkill read used by IsFamOverkill; semantic label unconfirmed", "confidence": "hypothesis"},
            {"offset": "0x124", "type": "int32", "meaning": "Current alcohol; eligibility curAlcohol and Femme hook compare", "confidence": "confirmed-static"},
            {"offset": "0x12c", "type": "int32", "meaning": "Max alcohol; eligibility maxAlcohol and Fam alcohol max threshold", "confidence": "confirmed-static"},
        ],
    },
]
