// PreAnalyzeConfig.java - Ghidra headless pre-script for task p01.
//
// The shipping exe is a 151 MB UE5 binary with ~110 MB of executable code
// (~458k .pdata unwind ranges, ~275k primary functions). Ghidra 12.2's default
// analyzer set is too heavy for this single program on a 16 GB RDP VM:
//
//   * "Create Address Tables" scans the whole address space and exhausted a
//     12 GB heap in AddressTableAnalyzer (OOM).
//   * "x86 Constant Reference Analyzer" (ConstantPropagationAnalyzer) filled
//     the full 12 GB heap and spent >9 minutes GC-thrashing over the ~110 MB
//     .text without finishing.
//   * "Decompiler Parameter ID" is documented by Ghidra as taking a
//     SIGNIFICANT amount of time; it is disabled explicitly (Ghidra normally
//     leaves it off for large programs).
//
// None of these is required for the p01 deliverables: function inventory and
// call edges come from disassembly + .pdata + UE reflection tables, string
// xrefs come from direct references created during disassembly, and targeted
// key functions are decompiled on demand by DecompileTargets.java after
// analysis. "Decompiler Switch Analysis" is kept enabled because it improves
// switch recovery in the targeted pseudo-C.
//
// Usage (preScript):
//   PreAnalyzeConfig.java

import ghidra.app.script.GhidraScript;
import ghidra.framework.options.Options;

public class PreAnalyzeConfig extends GhidraScript {
    private static final String[] DISABLE = {
        "Create Address Tables",
        "x86 Constant Reference Analyzer",
        "Decompiler Parameter ID",
    };

    @Override
    public void run() throws Exception {
        Options analyzers = currentProgram.getOptions("Analyzers");
        for (String name : DISABLE) {
            boolean before = analyzers.getBoolean(name, true);
            analyzers.setBoolean(name, false);
            boolean after = analyzers.getBoolean(name, false);
            println("PreAnalyzeConfig: " + name + " " + before + " -> " + after);
            if (after) {
                throw new RuntimeException("failed to disable analyzer: " + name);
            }
        }
    }
}
