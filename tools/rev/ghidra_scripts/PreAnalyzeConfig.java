// PreAnalyzeConfig.java - Ghidra headless pre-script for task p01.
//
// The shipping exe is a 151 MB UE5 binary with ~110 MB of executable code.
// Ghidra 12.2's default "Create Address Tables" one-shot analyzer scans the
// whole address space and exhausted a 12 GB heap in AddressTableAnalyzer.
// That analyzer is not needed by this pipeline (reflection tables come from
// native_reflection.py; functions/strings/call edges come from the PE
// exception handler and recursive disassembly), so disable it before analysis
// starts. All other analyzers stay at their defaults.
//
// Usage (preScript):
//   PreAnalyzeConfig.java

import ghidra.app.script.GhidraScript;
import ghidra.framework.options.Options;

public class PreAnalyzeConfig extends GhidraScript {
    @Override
    public void run() throws Exception {
        Options analyzers = currentProgram.getOptions("Analyzers");
        boolean before = analyzers.getBoolean("Create Address Tables", true);
        analyzers.setBoolean("Create Address Tables", false);
        boolean after = analyzers.getBoolean("Create Address Tables", false);
        println("PreAnalyzeConfig: Create Address Tables " + before + " -> " + after);
        if (after) {
            throw new RuntimeException("failed to disable Create Address Tables analyzer");
        }
    }
}
