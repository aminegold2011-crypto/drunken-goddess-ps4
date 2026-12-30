// DecompileTargets.java - Ghidra headless post-script for task p01.
//
// Decompiles a list of selected target functions from an already-analysed
// project and writes pseudo-C files plus a manifest. No original bytes are
// included beyond the decompiler output.
//
// Usage (postScript, with -process <project> -noanalysis):
//   DecompileTargets.java <out-dir> <targets.tsv>
//
// targets.tsv: key<TAB>name<TAB>address_hex<TAB>note   (# lines ignored)

import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class DecompileTargets extends GhidraScript {

    static String jstr(String s) {
        if (s == null) return "null";
        StringBuilder b = new StringBuilder(s.length() + 16);
        b.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': b.append("\\\""); break;
                case '\\': b.append("\\\\"); break;
                case '\n': b.append("\\n"); break;
                case '\r': b.append("\\r"); break;
                case '\t': b.append("\\t"); break;
                default:
                    if (c < 0x20 || c == 0x7f) b.append(String.format("\\u%04x", (int) c));
                    else b.append(c);
            }
        }
        b.append('"');
        return b.toString();
    }

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args == null || args.length < 2) {
            printerr("Usage: DecompileTargets.java <out-dir> <targets.tsv>");
            return;
        }
        File outDir = new File(args[0]);
        outDir.mkdirs();
        File targetsFile = new File(args[1]);
        List<String[]> targets = new ArrayList<>();
        try (BufferedReader br = new BufferedReader(new InputStreamReader(new FileInputStream(targetsFile), StandardCharsets.UTF_8))) {
            String line;
            while ((line = br.readLine()) != null) {
                line = line.trim();
                if (line.isEmpty() || line.startsWith("#")) continue;
                String[] p = line.split("\t");
                if (p.length < 3) continue;
                targets.add(new String[]{p[0], p[1], p[2], p.length > 3 ? p[3] : ""});
            }
        }

        FunctionManager fm = currentProgram.getFunctionManager();
        AddressSpace space = currentProgram.getAddressFactory().getDefaultAddressSpace();
        DecompInterface ifc = new DecompInterface();
        ifc.toggleCCode(true);
        ifc.toggleSyntaxTree(false);
        ifc.setSimplificationStyle("decompile");
        ifc.openProgram(currentProgram);

        Writer mw = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(new File(outDir, "decompile_manifest.jsonl")), StandardCharsets.UTF_8));
        int ok = 0, fail = 0;
        for (String[] t : targets) {
            String key = t[0], name = t[1], addrStr = t[2];
            long off;
            try {
                off = Long.decode(addrStr);
            } catch (Exception e) {
                printerr("bad address " + addrStr + " for " + name);
                fail++;
                continue;
            }
            Address addr = space.getAddress(off);
            Function f = fm.getFunctionAt(addr);
            if (f == null) f = fm.getFunctionContaining(addr);
            boolean createdOnDemand = false;
            if (f == null) {
                // UE exec/getter thunks are often omitted from .pdata and may not
                // be discovered by auto-analysis; disassemble and create the
                // function on demand from the requested entry address.
                int tx = -1;
                try {
                    if (currentProgram.getMemory().contains(addr)) {
                        tx = currentProgram.startTransaction("DecompileTargets on-demand function");
                        DisassembleCommand dcmd = new DisassembleCommand(addr, null, true);
                        dcmd.applyTo(currentProgram, getMonitor());
                        CreateFunctionCmd ccmd = new CreateFunctionCmd(addr);
                        ccmd.applyTo(currentProgram, getMonitor());
                        f = fm.getFunctionAt(addr);
                        if (f != null) createdOnDemand = true;
                    }
                } catch (Exception e) {
                    printerr("on-demand function creation failed at " + addrStr + ": " + e.getMessage());
                } finally {
                    if (tx != -1) {
                        currentProgram.endTransaction(tx, true);
                    }
                }
            }
            if (f == null) {
                mw.write("{\"key\":" + jstr(key) + ",\"name\":" + jstr(name) + ",\"requested\":\"" + addrStr +
                         "\",\"ok\":false,\"error\":\"no function at address\"}\n");
                fail++;
                continue;
            }
            long t0 = System.currentTimeMillis();
            DecompileResults res = null;
            String err = "";
            try {
                res = ifc.decompileFunction(f, 180, getMonitor());
            } catch (Exception e) {
                err = e.getClass().getSimpleName() + ": " + e.getMessage();
            }
            String c = null;
            if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null) {
                c = res.getDecompiledFunction().getC();
            } else if (err.isEmpty()) {
                err = res == null ? "null result" : res.getErrorMessage();
            }
            long ms = System.currentTimeMillis() - t0;
            if (c != null) {
                // Ghidra's decompiler emits platform line endings; normalize to
                // LF so committed .c bytes/hashes are identical on every OS.
                c = c.replace("\r\n", "\n").replace('\r', '\n');
            }
            if (c == null || c.isEmpty()) {
                mw.write("{\"key\":" + jstr(key) + ",\"name\":" + jstr(name) + ",\"requested\":\"" + addrStr +
                         "\",\"entry\":\"0x" + Long.toHexString(f.getEntryPoint().getOffset()) +
                         "\",\"ok\":false,\"error\":" + jstr(err == null ? "decompile failed" : err) +
                         ",\"ms\":" + ms + "}\n");
                fail++;
                continue;
            }
            String file = name + ".c";
            try (Writer w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(new File(outDir, file)), StandardCharsets.UTF_8))) {
                w.write("// Decompiled by Ghidra headless (p01 pipeline): " + key + " / " + name + "\n");
                w.write("// Requested address: " + addrStr + "\n");
                w.write("// Function entry: 0x" + Long.toHexString(f.getEntryPoint().getOffset()) + "\n");
                w.write("// Ghidra function: " + f.getName() + "  namespace: " + f.getParentNamespace().getName(true) + "\n");
                w.write("// Body addresses: " + f.getBody().getNumAddresses() + "\n");
                w.write("// ---------------------------------------------------------------\n");
                w.write(c);
                if (!c.endsWith("\n")) w.write("\n");
            }
            mw.write("{\"key\":" + jstr(key) + ",\"name\":" + jstr(name) + ",\"requested\":\"" + addrStr +
                     "\",\"entry\":\"0x" + Long.toHexString(f.getEntryPoint().getOffset()) +
                     "\",\"ghidra_name\":" + jstr(f.getName()) +
                     ",\"namespace\":" + jstr(f.getParentNamespace().getName(true)) +
                     ",\"size\":" + f.getBody().getNumAddresses() +
                     ",\"created_on_demand\":" + (createdOnDemand ? "true" : "false") +
                     ",\"ok\":true,\"file\":" + jstr(file) + ",\"chars\":" + c.length() + ",\"ms\":" + ms + "}\n");
            ok++;
            println("DecompileTargets: " + name + " @ " + addrStr + " -> " + c.length() + " chars in " + ms + "ms");
        }
        mw.close();
        ifc.dispose();
        println("DecompileTargets: ok=" + ok + " fail=" + fail);
    }
}
