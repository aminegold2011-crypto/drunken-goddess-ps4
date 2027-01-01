#!/usr/bin/env python3
"""Verify PS4 NIDs for the libScePad functions used by src/input/ps4_input.cpp.

The PS4 NID algorithm is implemented independently (same as
tools/audio/verify_ps4_audio_nids.py):

    digest = SHA1(symbol_name || 0x518d64a635ded8c1e6b039b1c3e55230)
    nid11  = base64_custom(byte_swap64(digest[0:8]))
    u64_le = int.from_bytes(digest[0:8], "little")

Expected values below were cross-checked against two independent third-party
PS4 emulator implementations (not Sony documentation):

  * shadPS4, commit 303e15884a4b01fe61f31b4b56898383d97267ca,
    src/core/libraries/pad/pad.cpp (29,442 bytes, SHA-256
    2d7ca49f2f13a98db8613f21a6aa51e5286708d142845245bba4853f3c112e2a),
    RegisterLib() 11-char NID strings. The full 89-entry scePad* table is
    embedded below.
  * fpPS4, commit accf9ec255e6d102aef5c1a9cf04a8059cb769b9,
    src/ps4_libscepad.pas (11,082 bytes, SHA-256
    f65b210b4a9f4a6a6279af10e4c27647f10050576f96bbf4bc5705e5ebd775e6),
    Load_libScePad() u64 little-endian NID constants.

OpenOrbis side (tag v0.5.4, commit b458dfd9d2f5c40aa249b127c9b9b4488afdc686):
  * include/orbis/Pad.h (3,920 bytes, SHA-256
    aba1a03c45155d6a4a926ee78f3cc8261a270e4254b6d0e4ba81b552e9448c0c)
    declares scePadInit/Open/Close/Read/ReadState/GetControllerInformation.
  * include/orbis/_types/pad.h (2,891 bytes, SHA-256
    4b71d30c7f070bd8574c0b9b5d00a876fa7767501aa033fbb67402fa871151fc)
    defines ORBIS_PAD_PORT_TYPE_STANDARD and the OrbisPadData layout.
  * samples/input/Makefile links the pad API with `-lScePad`.

Run from anywhere:

    python tools/input/verify_ps4_pad_nids.py

Exit status is 0 only if every computed NID matches every expected value.
No network access or original game files are needed.
"""

from __future__ import annotations

import hashlib
import sys

NID_SALT = bytes.fromhex("518d64a635ded8c1e6b039b1c3e55230")
NID_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-"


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


# symbol, purpose, expected_nid (shadPS4), expected_u64 (fpPS4 or None)
REQUIRED = [
    ("scePadInit", "process-global pad init (Ps4PadSource::init)",
     "hv1luiJrqQM", 0x86FD65BA226BA903),
    ("scePadOpen", "open standard DS4 slot 0 (Ps4PadSource::open)",
     "xk0AcarP3V4", 0xC64D0071AACFDD5E),
    ("scePadReadState", "default per-frame read (Ps4PadSource::read)",
     "YndgXqQVV7c", 0x6277605EA41557B7),
    ("scePadRead", "documented fallback read count=1 (Ps4PadSource::read)",
     "q1cHNfGycLI", 0xAB570735F1B270B2),
    ("scePadClose", "close handle on stop/disconnect (Ps4PadSource::close)",
     "6ncge5+l5Qs", 0xEA77207B9FA5E50B),
    ("scePadGetControllerInformation", "optional diagnostic controller info",
     "gjP9-KQzoUk", 0x8233FDFCA433A149),
]

OPTIONAL = [
    ("scePadOpenExt", "extended open (not used; header prototype has OrbisPadExtParam*)",
     "WFIiSfXGUq8", 0x58522249F5C652AF),
    ("scePadGetHandle", "lookup existing handle (not used; Pad.md says unclear when valid)",
     "u1GRHp+oWoY", 0xBB51911E9FA85A86),
    ("scePadSetVibration", "optional rumble (no VDF binding; not called)",
     "yFVnOdGxvZY", 0xC8556739D1B1BD96),
    ("scePadSetLightBar", "optional light bar (no VDF binding; not called)",
     "RR4novUEENY", 0x451E27A2F50410D6),
    ("scePadResetLightBar", "optional light bar reset (not called)",
     "DscD1i9HX1w", 0x0EC703D62F475F5C),
]

# Full 89-entry scePad* RegisterLib() table from shadPS4 pad.cpp at the commit
# above (extracted verbatim from `lib.Export<&fn>("nid")` lines).
SHADPS4_PAD_FULL = [
    ("scePadClose", "6ncge5+l5Qs"),
    ("scePadConnectPort", "kazv1NzSB8c"),
    ("scePadDeviceClassGetExtendedInformation", "AcslpN1jHR8"),
    ("scePadDeviceClassParseData", "IHPqcbc0zCA"),
    ("scePadDeviceOpen", "d7bXuEBycDI"),
    ("scePadDisableVibration", "0aziJjRZxqQ"),
    ("scePadDisconnectDevice", "pnZXireDoeI"),
    ("scePadDisconnectPort", "9ez71nWSvD0"),
    ("scePadEnableAutoDetect", "77ooWxGOIVs"),
    ("scePadEnableExtensionPort", "+cE4Jx431wc"),
    ("scePadEnableSpecificDeviceClass", "E1KEw5XMGQQ"),
    ("scePadEnableUsbConnection", "DD-KiRLBqkQ"),
    ("scePadGetBluetoothAddress", "Q66U8FdrMaw"),
    ("scePadGetCapability", "qtasqbvwgV4"),
    ("scePadGetControllerInformation", "gjP9-KQzoUk"),
    ("scePadGetDataInternal", "Uq6LgTJEmQs"),
    ("scePadGetDeviceId", "hDgisSGkOgw"),
    ("scePadGetDeviceInfo", "4rS5zG7RFaM"),
    ("scePadGetExtensionUnitInfo", "1DmZjZAuzEM"),
    ("scePadGetExtControllerInformation", "hGbf2QTBmqc"),
    ("scePadGetFeatureReport", "PZSoY8j0Pko"),
    ("scePadGetHandle", "u1GRHp+oWoY"),
    ("scePadGetIdleCount", "kiA9bZhbnAg"),
    ("scePadGetInfo", "1Odcw19nADw"),
    ("scePadGetInfoByPortType", "4x5Im8pr0-4"),
    ("scePadGetLicenseControllerInformation", "vegw8qax5MI"),
    ("scePadGetMotionSensorPosition", "WPIB7zBWxVE"),
    ("scePadGetMotionTimerUnit", "k4+nDV9vbT0"),
    ("scePadGetSphereRadius", "do-JDWX+zRs"),
    ("scePadGetVersionInfo", "QuOaoOcSOw0"),
    ("scePadInit", "hv1luiJrqQM"),
    ("scePadIsBlasterConnected", "bi0WNvZ1nug"),
    ("scePadIsChargingCableConnected", "UeUUvNOgXKU"),
    ("scePadIsDS4Connected", "mEC+xJKyIjQ"),
    ("scePadIsLightBarBaseBrightnessControllable", "d2Qk-i8wGak"),
    ("scePadIsMoveConnected", "4y9RNPSBsqg"),
    ("scePadIsMoveReproductionModel", "9e56uLgk5y0"),
    ("scePadIsValidHandle", "pFTi-yOrVeQ"),
    ("scePadMbusInit", "CfwUlQtCFi4"),
    ("scePadMbusTerm", "s7CvzS+9ZIs"),
    ("scePadOpen", "xk0AcarP3V4"),
    ("scePadOpenExt", "WFIiSfXGUq8"),
    ("scePadOpenExt2", "71E9e6n+2R8"),
    ("scePadOutputReport", "DrUu8cPrje8"),
    ("scePadRead", "q1cHNfGycLI"),
    ("scePadReadBlasterForTracker", "fm1r2vv5+OU"),
    ("scePadReadExt", "QjwkT2Ycmew"),
    ("scePadReadForTracker", "2NhkFTRnXHk"),
    ("scePadReadHistory", "3u4M8ck9vJM"),
    ("scePadReadState", "YndgXqQVV7c"),
    ("scePadReadStateExt", "5Wf4q349s+Q"),
    ("scePadResetLightBar", "DscD1i9HX1w"),
    ("scePadResetLightBarAll", "+4c9xRLmiXQ"),
    ("scePadResetLightBarAllByPortType", "+Yp6+orqf1M"),
    ("scePadResetOrientation", "rIZnR6eSpvk"),
    ("scePadResetOrientationForTracker", "jbAqAvLEP4A"),
    ("scePadSetAngularVelocityBiasCorrectionState", "KLmYx9ij2h0"),
    ("scePadSetAngularVelocityDeadbandState", "r44mAxdSG+U"),
    ("scePadSetAutoPowerOffCount", "ew647HuKi2Y"),
    ("scePadSetButtonRemappingInfo", "MbTt1EHYCTg"),
    ("scePadSetConnection", "MLA06oNfF+4"),
    ("scePadSetExtensionReport", "bsbHFI0bl5s"),
    ("scePadSetFeatureReport", "xqgVCEflEDY"),
    ("scePadSetForceIntercepted", "lrjFx4xWnY8"),
    ("scePadSetLightBar", "RR4novUEENY"),
    ("scePadSetLightBarBaseBrightness", "dhQXEvmrVNQ"),
    ("scePadSetLightBarBlinking", "etaQhgPHDRY"),
    ("scePadSetLightBarForTracker", "iHuOWdvQVpg"),
    ("scePadSetLoginUserNumber", "o-6Y99a8dKU"),
    ("scePadSetMotionSensorState", "clVvL4ZDntw"),
    ("scePadSetProcessFocus", "flYYxek1wy8"),
    ("scePadSetProcessPrivilege", "DmBx8K+jDWw"),
    ("scePadSetProcessPrivilegeOfButtonRemapping", "FbxEpTRDou8"),
    ("scePadSetShareButtonMaskForRemotePlay", "yah8Bk4TcYY"),
    ("scePadSetTiltCorrectionState", "vDLMoJLde8I"),
    ("scePadSetUserColor", "z+GEemoTxOo"),
    ("scePadSetVibration", "yFVnOdGxvZY"),
    ("scePadSetVibrationForce", "8BOObG94-tc"),
    ("scePadSetVrTrackingMode", "--jrY4SHfm8"),
    ("scePadShareOutputData", "zFJ35q3RVnY"),
    ("scePadStartRecording", "80XdmVYsNPA"),
    ("scePadStopRecording", "gAHvg6JPIic"),
    ("scePadSwitchConnection", "Oi7FzRWFr0Y"),
    ("scePadVertualDeviceAddDevice", "0MB5x-ieRGI"),
    ("scePadVirtualDeviceAddDevice", "N7tpsjWQ87s"),
    ("scePadVirtualDeviceDeleteDevice", "PFec14-UhEQ"),
    ("scePadVirtualDeviceDisableButtonRemapping", "pjPCronWdxI"),
    ("scePadVirtualDeviceGetRemoteSetting", "LKXfw7VJYqg"),
    ("scePadVirtualDeviceInsertData", "IWOyO5jKuZg"),
]


def verify_rows(rows, kind: str) -> int:
    failures = 0
    print(f"== {kind} ({len(rows)} symbols) ==")
    print(f"{'symbol':36s} {'nid':12s} {'u64_le':18s} {'shadPS4':8s} {'fpPS4':8s}")
    for symbol, purpose, expected_nid, expected_u64 in rows:
        nid, u64, _raw = compute_nid(symbol)
        ok_nid = nid == expected_nid
        ok_u64 = expected_u64 is None or u64 == expected_u64
        failures += (0 if ok_nid else 1) + (0 if ok_u64 else 1)
        fp_text = "n/a" if expected_u64 is None else ("ok" if ok_u64 else "MISMATCH")
        print(f"{symbol:36s} {nid:12s} 0x{u64:016x}   "
              f"{'ok' if ok_nid else 'MISMATCH':8s} {fp_text:8s}  {purpose}")
    print()
    return failures


def verify_full() -> int:
    failures = 0
    bad = []
    for symbol, expected_nid in SHADPS4_PAD_FULL:
        nid, _u64, _raw = compute_nid(symbol)
        if nid != expected_nid:
            failures += 1
            bad.append((symbol, expected_nid, nid))
    matched = len(SHADPS4_PAD_FULL) - len(bad)
    print(f"== shadPS4 full pad RegisterLib table: {matched}/{len(SHADPS4_PAD_FULL)} matched ==")
    for symbol, expected_nid, nid in bad:
        print(f"  MISMATCH {symbol}: shadPS4={expected_nid} computed={nid}")
    return failures


def verify_all() -> int:
    failures = verify_rows(REQUIRED, "REQUIRED")
    failures += verify_rows(OPTIONAL, "OPTIONAL")
    failures += verify_full()
    return failures


def main() -> int:
    failures = verify_all()
    if failures:
        print(f"FAIL: {failures} NID mismatch(es)")
        return 1
    print(f"PASS: {len(REQUIRED)} required + {len(OPTIONAL)} optional symbols verified; "
          f"{len(SHADPS4_PAD_FULL)}/{len(SHADPS4_PAD_FULL)} shadPS4 pad RegisterLib "
          f"exports matched; {len(REQUIRED) + len(OPTIONAL)}/{len(REQUIRED) + len(OPTIONAL)} "
          f"match fpPS4 u64 NIDs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
