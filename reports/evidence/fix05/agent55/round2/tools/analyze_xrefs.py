#!/usr/bin/env python3
"""Direct inter-function call/tail-jump xref scan of the agent-55 owner-adapter Orbis ELF."""
import bisect
import re
from pathlib import Path

work = Path(r"C:\dgps4-a55\work\orbis")
disasm = work / "disasm-a55.txt"
out = work / "elf_decode_xrefs_a55.txt"

targets = [
    # OpenH264 decode closure
    ("WelsCreateDecoder", "<WelsCreateDecoder>"),
    ("WelsDestroyDecoder", "<WelsDestroyDecoder>"),
    ("ps4OpenH264HookCompiled", "<_ZN2dg5video23ps4OpenH264HookCompiledEv>"),
    ("createPs4OpenH264DecodeHook", "<_ZN2dg5video27createPs4OpenH264DecodeHookEv>"),
    # FDK-AAC closure
    ("aacDecoder_Open", "<aacDecoder_Open>"),
    ("aacDecoder_ConfigRaw", "<aacDecoder_ConfigRaw>"),
    ("aacDecoder_Fill", "<aacDecoder_Fill>"),
    ("aacDecoder_DecodeFrame", "<aacDecoder_DecodeFrame>"),
    ("aacDecoder_Close", "<aacDecoder_Close>"),
    ("aacDecoder_SetParam", "<aacDecoder_SetParam>"),
    ("aacDecoder_GetStreamInfo", "<aacDecoder_GetStreamInfo>"),
    # in-tree AAC wrapper
    ("AacDecoder::open", "<_ZN2dg5video10AacDecoder4openE"),
    ("AacDecoder::decodeAccessUnit", "<_ZN2dg5video10AacDecoder16decodeAccessUnitE"),
    ("AacDecoder::flush", "<_ZN2dg5video10AacDecoder5flushE"),
    ("aacDecoderCompiled", "<_ZN2dg5video18aacDecoderCompiledEv>"),
    # owner-adapter source API (demuxer-borrowing overload)
    ("Mp4MovieAudioPcmSource::open(Mp4Demuxer const&)", "<_ZN2dg5video22Mp4MovieAudioPcmSource4openERKNS0_10Mp4DemuxerEPNSt3__112basic_string"),
    ("Mp4MovieAudioPcmSource::seekTo", "<_ZN2dg5video22Mp4MovieAudioPcmSource6seekToE"),
    ("Mp4MovieAudioPcmSource::beginAtPresentationFrame", "<_ZN2dg5video22Mp4MovieAudioPcmSource24beginAtPresentationFrameE"),
    ("Mp4MovieAudioPcmSource::readPcm", "<_ZN2dg5video22Mp4MovieAudioPcmSource7readPcmE"),
    ("Mp4MovieAudioPcmSource::decodeNextAccessUnit", "<_ZN2dg5video22Mp4MovieAudioPcmSource20decodeNextAccessUnitE"),
    ("Mp4MovieAudioPcmSource::totalPresentationFrames", "<_ZNK2dg5video22Mp4MovieAudioPcmSource23totalPresentationFramesE"),
    ("Mp4MovieAudioPcmSource::close", "<_ZN2dg5video22Mp4MovieAudioPcmSource5closeEv>"),
    ("Mp4Demuxer::openFile", "<_ZN2dg5video10Mp4Demuxer8openFileE"),
    # movie audio playback chain
    ("MovieAudioPlayback::prepare", "<_ZN2dg7runtime18MovieAudioPlayback7prepareE"),
    ("MovieAudioPlayback::start", "<_ZN2dg7runtime18MovieAudioPlayback5startE"),
    ("MovieAudioPlayback::seek", "<_ZN2dg7runtime18MovieAudioPlayback4seekE"),
    ("MovieAudioPlayback::stop", "<_ZN2dg7runtime18MovieAudioPlayback4stopEv>"),
    ("MovieAudioPlayback::renderFloat", "<_ZN2dg7runtime18MovieAudioPlayback10renderFloatE"),
    ("mixMovieAudio", "<_ZN2dg7runtime13mixMovieAudioE"),
    ("MovieAudioGrainFeeder::renderFloat", "<_ZN2dg5video21MovieAudioGrainFeeder11renderFloatE"),
    ("MovieAudioGrainFeeder::seek", "<_ZN2dg5video21MovieAudioGrainFeeder4seekE"),
    ("MovieAudioGrainFeeder::restart", "<_ZN2dg5video21MovieAudioGrainFeeder7restartE"),
    ("MovieAudioGrainFeeder::setSource", "<_ZN2dg5video21MovieAudioGrainFeeder9setSourceE"),
    ("MovieAudioGrainFeeder::renderGrainLocked", "<_ZN2dg5video21MovieAudioGrainFeeder17renderGrainLockedE"),
    # PS4 runtime ports / audio thread / presentation
    ("Ps4AudioRuntime::openWithCallback", "<_ZN2dg5audio15Ps4AudioRuntime16openWithCallbackE"),
    ("Ps4RuntimePorts::Impl::audioRenderCallback", "<_ZN2dg6ps4app15Ps4RuntimePorts4Impl19audioRenderCallbackE"),
    ("Ps4RuntimePorts::playMovie", "<_ZN2dg6ps4app15Ps4RuntimePorts9playMovieE"),
    ("Ps4RuntimePorts::playBootLogo", "<_ZN2dg6ps4app15Ps4RuntimePorts12playBootLogoE"),
    ("Ps4RuntimePorts::tickBootVideo", "<_ZN2dg6ps4app15Ps4RuntimePorts13tickBootVideoE"),
    ("Ps4VideoPresentation::tick", "<_ZN2dg7runtime20Ps4VideoPresentation4tickE"),
    ("Ps4VideoPresentation::present", "<_ZN2dg7runtime20Ps4VideoPresentation7presentE"),
    ("Ps4AudioOutClock::submitGrain", "<_ZN2dg5video16Ps4AudioOutClock11submitGrainE"),
]

header_re = re.compile(r"^([0-9a-f]+) <(.+)>:$")
inst_re = re.compile(r"^\s*([0-9a-f]+):\s+(callq|jmp|call|jmpq)\s+(.*)$")
target_addr_re = re.compile(r"^\s*(0x[0-9a-f]+)\s+<([^>]+)>")

# Pass 1: read function headers and instructions; remember caller ranges.
func_headers = []  # (start, name)
raw_hits = []      # (target_label, caller_start, caller_name, addr, mnemonic, target_str)
with disasm.open("r", encoding="utf-8", errors="replace") as f:
    cur_start = None
    cur_name = None
    for line in f:
        line = line.rstrip("\n")
        hm = header_re.match(line)
        if hm:
            cur_start = int(hm.group(1), 16)
            cur_name = hm.group(2)
            func_headers.append((cur_start, cur_name))
            continue
        im = inst_re.match(line)
        if not im or cur_start is None:
            continue
        addr = int(im.group(1), 16)
        operand = im.group(3)
        tm = target_addr_re.match(operand)
        if not tm:
            continue
        taddr = int(tm.group(1), 16)
        for label, needle in targets:
            if needle in operand:
                raw_hits.append((label, cur_start, cur_name, addr, im.group(2), taddr, operand.strip()))

starts = sorted({s for s, _ in func_headers})
# determine end of a caller function = next function header start
def func_end(start):
    i = bisect.bisect_right(starts, start)
    return starts[i] if i < len(starts) else 1 << 63

results = {label: [] for label, _ in targets}
for label, cstart, cname, addr, mn, taddr, operand in raw_hits:
    if cstart <= taddr < func_end(cstart):
        continue  # intra-function branch or self-alias, not a call xref
    results[label].append((addr, cname, mn, operand))

lines = []
lines.append("agent-55 fix05 round 2: inter-function direct call/tail-jump xref scan")
lines.append("ELF: drunken_goddess.elf, 10142000 bytes, sha256 47f0e481a8566beeb69c3905f0c514b52eab5a57018139da8a0769606f301607")
lines.append("Disassembly: llvm-objdump 20.1.8 -d --no-show-raw-insn (C:/Program Files/LLVM/bin/llvm-objdump.exe)")
lines.append("Only xrefs whose target address lies outside the caller function range are counted.")
lines.append("")
for label, _ in targets:
    rows = results[label]
    lines.append(f"== {label}: {len(rows)} xref(s)")
    for addr, fn, mn, operand in rows[:10]:
        lines.append(f"   {addr:x}: {mn} -> {label}  [caller: {fn}]")
    if len(rows) > 10:
        lines.append(f"   ... ({len(rows) - 10} more)")
lines.append("")
decode_names = ["WelsCreateDecoder", "WelsDestroyDecoder", "aacDecoder_Open", "aacDecoder_ConfigRaw",
                "aacDecoder_Fill", "aacDecoder_DecodeFrame", "aacDecoder_Close", "aacDecoder_SetParam",
                "aacDecoder_GetStreamInfo"]
dec_total = sum(len(results[n]) for n in decode_names)
lines.append(f"Decode-library direct call xrefs (OpenH264 + FDK-AAC): {dec_total}")
chain_names = ["Mp4MovieAudioPcmSource::open(Mp4Demuxer const&)", "Mp4MovieAudioPcmSource::readPcm",
               "Mp4Demuxer::openFile", "MovieAudioPlayback::prepare", "MovieAudioPlayback::start",
               "MovieAudioPlayback::seek", "MovieAudioPlayback::stop", "mixMovieAudio",
               "MovieAudioGrainFeeder::renderFloat", "Ps4AudioRuntime::openWithCallback",
               "Ps4RuntimePorts::Impl::audioRenderCallback", "Ps4RuntimePorts::tickBootVideo", "Ps4VideoPresentation::tick"]
lines.append("")
for n in chain_names:
    lines.append(f"CHAIN {n}: {len(results[n])} xref(s)")
text = "\n".join(lines) + "\n"
out.write_text(text, encoding="utf-8")
print(text)
