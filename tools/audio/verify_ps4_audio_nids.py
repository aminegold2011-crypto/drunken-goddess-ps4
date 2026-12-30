#!/usr/bin/env python3
"""Verify PS4 NIDs required by the clean-room audio backend (libSceAudioOut).

The PS4 NID algorithm is implemented independently from the description in
ps4-payload-dev/sdk (crt/nid.c, host/bin/orbis-nid.c) and shadPS4
(src/core/kernel/nid.h):

    digest = SHA1(symbol_name || 0x518d64a635ded8c1e6b039b1c3e55230)
    nid11  = base64_custom(byte_swap64(digest[0:8]))
    u64_le = int.from_bytes(digest[0:8], "little")

Expected values below are cross-checked against two independent third-party
PS4 emulator implementations (not Sony documentation):

  * shadPS4, commit c8cca1063f9f821761dde6dbda08a19781f121de,
    src/core/libraries/audio/audioout.cpp, RegisterLib() (11-char NID strings;
    the full 71-entry table is embedded below) and
    src/core/libraries/system/userservice.cpp (sceUserServiceInitialize).
  * fpPS4, commit 04cefd43e6fddd1ab033e7980cd356d14c964905,
    src/audio/ps4_libsceaudioout.pas, Load_libSceAudioOut() (u64 little-endian
    NID constants).

Run from anywhere:

    python tools/audio/verify_ps4_audio_nids.py

Exit status is 0 only if every computed NID matches every available expected
value. No network access or original game files are needed.
"""

from __future__ import annotations

import hashlib
import sys

NID_SALT = bytes.fromhex("518d64a635ded8c1e6b039b1c3e55230")
NID_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-"

SAMPLE_RATE_HZ = 48000
ALLOWED_BLOCK_FRAMES = tuple(range(256, 2049, 256))
VOLUME_0DB = 32768


def compute_nid(symbol: str) -> tuple[str, int, bytes]:
    """Return (11-char NID, little-endian u64 NID, first 8 SHA-1 bytes)."""
    digest = hashlib.sha1(symbol.encode("ascii") + NID_SALT).digest()
    raw8 = digest[:8]
    value = int.from_bytes(raw8, "little")
    chars = []
    for i in range(10):
        chars.append(NID_ALPHABET[(value >> (58 - i * 6)) & 0x3F])
    chars.append(NID_ALPHABET[(value & 0x0F) * 4])
    return "".join(chars), value, raw8


# symbol, library, purpose, expected_nid (shadPS4), expected_u64 (fpPS4 or None)
REQUIRED = [
    ("sceAudioOutInit", "libSceAudioOut", "one-time audio system init", "JfEPXVxhFqA", 0x25F10F5D5C6116A0),
    ("sceAudioOutOpen", "libSceAudioOut", "open MAIN port (48 kHz stereo)", "ekNvsT22rsY", 0x7A436FB13DB6AEC6),
    ("sceAudioOutOutput", "libSceAudioOut", "submit/block/drain PCM block", "QOQtbeDqsT4", 0x40E42D6DE0EAB13E),
    ("sceAudioOutOutputs", "libSceAudioOut", "optional multi-port submit", "w3PdaSTSwGE", 0xC373DD6924D2C061),
    ("sceAudioOutClose", "libSceAudioOut", "close port handle", "s1--uE9mBFw", 0xB35FFFB84F66045C),
    ("sceAudioOutSetVolume", "libSceAudioOut", "per-channel port volume (0..32768)", "b+uAV89IlxE", 0x6FEB8057CF489711),
    ("sceAudioOutGetPortState", "libSceAudioOut", "query output/channel state", "GrQ9s4IrNaQ", 0x1AB43DB3822B35A4),
    ("sceAudioOutGetLastOutputTime", "libSceAudioOut", "last output timestamp (units unverified)", "Ptlts326pds", 0x3ED96DB37DBAA5DB),
    ("sceAudioOutGetSystemState", "libSceAudioOut", "query loudness/system state", "R5hemoKKID8", 0x47985E9A828A203F),
    ("sceAudioOutSetMixLevelPadSpk", "libSceAudioOut", "PADSPK mix level (not used initially)", "wVwPU50pS1c", 0xC15C0F539D294B57),
]

OPTIONAL = [
    ("sceAudioOutOpenEx", "libSceAudioOut", "extended open (prototype unknown)", "qLpSK75lXI4", None),
    ("sceAudioOutGetInfo", "libSceAudioOut", "port info (struct unknown)", "-00OAutAw+c", None),
    ("sceAudioOutMasteringInit", "libSceAudioOut", "system mastering chain init", "xX4RLegarbg", None),
    ("sceAudioOutMasteringSetParam", "libSceAudioOut", "system mastering chain params", "4055yaUg3EY", None),
    ("sceAudioOutMasteringGetState", "libSceAudioOut", "system mastering chain state", "r+qKw+ueD+Q", None),
    ("sceAudioOutMasteringTerm", "libSceAudioOut", "system mastering chain teardown", "RVWtUgoif5o", None),
    ("sceAudioOutSuspendResume", "libSceAudioOut", "suspend/resume helper", "95bdtHdNUic", None),
    ("sceAudioOutDeviceIdOpen", "libSceAudioOutDeviceService", "device id open", "cx2dYFbzIAg", None),
    ("sceAudioDeviceControlGet", "libSceAudioDeviceControl", "device control get", "tKumjQSzhys", None),
    ("sceAudioDeviceControlSet", "libSceAudioDeviceControl", "device control set", "5ChfcHOf3SM", None),
    ("sceAudioOutSparkControlSetEqCoef", "libSceAudioOutSparkControl", "Spark EQ coefficients", "Mt7JB3lOyJk", None),
    ("sceAudioOutSetSystemDebugState", "libSceDbgAudioOut", "debug loudness state", "7UsdDOEvjlk", None),
    ("sceUserServiceInitialize", "libSceUserService", "optional user service init (sample calls it)", "j3YMu1MVNNo", None),
]

# Full 71-entry RegisterLib() table from shadPS4 audioout.cpp at the commit above.
SHADPS4_AUDIOOUT_FULL = [
    ("sceAudioOutDeviceIdOpen", "cx2dYFbzIAg"),
    ("sceAudioDeviceControlGet", "tKumjQSzhys"),
    ("sceAudioDeviceControlSet", "5ChfcHOf3SM"),
    ("sceAudioOutA3dControl", "Iz9X7ISldhs"),
    ("sceAudioOutA3dExit", "9RVIoocOVAo"),
    ("sceAudioOutA3dInit", "n7KgxE8rOuE"),
    ("sceAudioOutAttachToApplicationByPid", "WBAO6-n0-4M"),
    ("sceAudioOutChangeAppModuleState", "O3FM2WXIJaI"),
    ("sceAudioOutClose", "s1--uE9mBFw"),
    ("sceAudioOutDetachFromApplicationByPid", "ol4LbeTG8mc"),
    ("sceAudioOutExConfigureOutputMode", "r1V9IFEE+Ts"),
    ("sceAudioOutExGetSystemInfo", "wZakRQsWGos"),
    ("sceAudioOutExPtClose", "xjjhT5uw08o"),
    ("sceAudioOutExPtGetLastOutputTime", "DsST7TNsyfo"),
    ("sceAudioOutExPtOpen", "4UlW3CSuCa4"),
    ("sceAudioOutExSystemInfoIsSupportedAudioOutExMode", "Xcj8VTtnZw0"),
    ("sceAudioOutGetFocusEnablePid", "I3Fwcmkg5Po"),
    ("sceAudioOutGetHandleStatusInfo", "Y3lXfCFEWFY"),
    ("sceAudioOutGetInfo", "-00OAutAw+c"),
    ("sceAudioOutGetInfoOpenNum", "RqmKxBqB8B4"),
    ("sceAudioOutGetLastOutputTime", "Ptlts326pds"),
    ("sceAudioOutGetPortState", "GrQ9s4IrNaQ"),
    ("sceAudioOutGetSimulatedBusUsableStatusByBusType", "c7mVozxJkPU"),
    ("sceAudioOutGetSimulatedHandleStatusInfo", "pWmS7LajYlo"),
    ("sceAudioOutGetSimulatedHandleStatusInfo2", "oPLghhAWgMM"),
    ("sceAudioOutGetSparkVss", "5+r7JYHpkXg"),
    ("sceAudioOutGetSystemState", "R5hemoKKID8"),
    ("sceAudioOutInit", "JfEPXVxhFqA"),
    ("sceAudioOutInitIpmiGetSession", "n16Kdoxnvl0"),
    ("sceAudioOutMasteringGetState", "r+qKw+ueD+Q"),
    ("sceAudioOutMasteringInit", "xX4RLegarbg"),
    ("sceAudioOutMasteringSetParam", "4055yaUg3EY"),
    ("sceAudioOutMasteringTerm", "RVWtUgoif5o"),
    ("sceAudioOutMbusInit", "-LXhcGARw3k"),
    ("sceAudioOutOpen", "ekNvsT22rsY"),
    ("sceAudioOutOpenEx", "qLpSK75lXI4"),
    ("sceAudioOutOutput", "QOQtbeDqsT4"),
    ("sceAudioOutOutputs", "w3PdaSTSwGE"),
    ("sceAudioOutPtClose", "MapHTgeogbk"),
    ("sceAudioOutPtGetLastOutputTime", "YZaq+UKbriQ"),
    ("sceAudioOutPtOpen", "xyT8IUCL3CI"),
    ("sceAudioOutSetConnections", "o4OLQQqqA90"),
    ("sceAudioOutSetConnectionsForUser", "QHq2ylFOZ0k"),
    ("sceAudioOutSetDevConnection", "r9KGqGpwTpg"),
    ("sceAudioOutSetHeadphoneOutMode", "08MKi2E-RcE"),
    ("sceAudioOutSetJediJackVolume", "18IVGrIQDU4"),
    ("sceAudioOutSetJediSpkVolume", "h0o+D4YYr1k"),
    ("sceAudioOutSetMainOutput", "KI9cl22to7E"),
    ("sceAudioOutSetMixLevelPadSpk", "wVwPU50pS1c"),
    ("sceAudioOutSetMorpheusParam", "eeRsbeGYe20"),
    ("sceAudioOutSetMorpheusWorkingMode", "IZrItPnflBM"),
    ("sceAudioOutSetPortConnections", "Gy0ReOgXW00"),
    ("sceAudioOutSetPortStatuses", "oRBFflIrCg0"),
    ("sceAudioOutSetRecMode", "ae-IVPMSWjU"),
    ("sceAudioOutSetSparkParam", "d3WL2uPE1eE"),
    ("sceAudioOutSetUsbVolume", "X7Cfsiujm8Y"),
    ("sceAudioOutSetVolume", "b+uAV89IlxE"),
    ("sceAudioOutSetVolumeDown", "rho9DH-0ehs"),
    ("sceAudioOutStartAuxBroadcast", "I91P0HAPpjw"),
    ("sceAudioOutStartSharePlay", "uo+eoPzdQ-s"),
    ("sceAudioOutStopAuxBroadcast", "AImiaYFrKdc"),
    ("sceAudioOutStopSharePlay", "teCyKKZPjME"),
    ("sceAudioOutSuspendResume", "95bdtHdNUic"),
    ("sceAudioOutSysConfigureOutputMode", "oRJZnXxok-M"),
    ("sceAudioOutSysGetHdmiMonitorInfo", "Tf9-yOJwF-A"),
    ("sceAudioOutSysGetSystemInfo", "y2-hP-KoTMI"),
    ("sceAudioOutSysHdmiMonitorInfoIsSupportedAudioOutMode", "YV+bnMvMfYg"),
    ("sceAudioOutSystemControlGet", "JEHhANREcLs"),
    ("sceAudioOutSystemControlSet", "9CHWVv6r3Dg"),
    ("sceAudioOutSparkControlSetEqCoef", "Mt7JB3lOyJk"),
    ("sceAudioOutSetSystemDebugState", "7UsdDOEvjlk"),
]


def verify(rows, kind: str) -> int:
    failures = 0
    print(f"== {kind} ({len(rows)} symbols) ==")
    print(f"{'symbol':36s} {'nid':12s} {'u64_le':18s} {'shadPS4':8s} {'fpPS4':8s}  purpose")
    for symbol, library, purpose, expected_nid, expected_u64 in rows:
        nid, u64, _raw = compute_nid(symbol)
        ok_nid = nid == expected_nid
        ok_u64 = expected_u64 is None or u64 == expected_u64
        failures += (0 if ok_nid else 1) + (0 if ok_u64 else 1)
        fp_text = "n/a" if expected_u64 is None else ("ok" if ok_u64 else "MISMATCH")
        print(f"{symbol:36s} {nid:12s} 0x{u64:016x}   {'ok' if ok_nid else 'MISMATCH':8s} {fp_text:8s}  {library}: {purpose}")
    print()
    return failures


def verify_full() -> int:
    failures = 0
    bad = []
    for symbol, expected_nid in SHADPS4_AUDIOOUT_FULL:
        nid, _u64, _raw = compute_nid(symbol)
        if nid != expected_nid:
            failures += 1
            bad.append((symbol, expected_nid, nid))
    print(f"== shadPS4 full audioout RegisterLib table: {len(SHADPS4_AUDIOOUT_FULL) - failures}/{len(SHADPS4_AUDIOOUT_FULL)} matched ==")
    for symbol, expected_nid, nid in bad:
        print(f"  MISMATCH {symbol}: shadPS4={expected_nid} computed={nid}")
    return failures


def main() -> int:
    failures = verify(REQUIRED, "REQUIRED")
    failures += verify(OPTIONAL, "OPTIONAL")
    failures += verify_full()
    print("Constants:")
    print(f"  SAMPLE_RATE_HZ       = {SAMPLE_RATE_HZ} (only rate accepted by PS4 AudioOut per third-party emulators)")
    print(f"  ALLOWED_BLOCK_FRAMES = {ALLOWED_BLOCK_FRAMES[0]}..{ALLOWED_BLOCK_FRAMES[-1]} step 256")
    print(f"  VOLUME_0DB           = {VOLUME_0DB} (1 << 15)")
    if failures:
        print(f"FAIL: {failures} NID mismatch(es)")
        return 1
    print(f"PASS: {len(REQUIRED) + len(OPTIONAL)} curated symbols verified (shadPS4 NIDs, "
          f"sceUserServiceInitialize from userservice.cpp); "
          f"{len(SHADPS4_AUDIOOUT_FULL)}/{len(SHADPS4_AUDIOOUT_FULL)} shadPS4 audioout RegisterLib exports matched; "
          f"{len(REQUIRED)}/{len(REQUIRED)} required symbols match fpPS4 u64 NIDs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
