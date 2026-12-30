// ExportDerived.java - Ghidra headless post-script for task p01.
//
// Exports compact, derived metadata from the analysed program into a raw work
// directory (NOT committed directly; tools/rev/build_indexes.py compacts and
// splits it into analysis/rev/):
//   functions.jsonl       one line per function: addr, name, namespace, size, flags
//   call_edges.jsonl      one line per function with callees: addr, callees[], ext[]
//   strings.jsonl         one line per defined string: addr, type, value, refs[]
//   memory_blocks.json    program memory blocks
//   export_summary.json   counts / program metadata
//
// Usage (postScript):
//   ExportDerived.java <out-dir>
//
// Derived from the analysed program only; no original bytes are copied.

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class ExportDerived extends GhidraScript {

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
                case '\b': b.append("\\b"); break;
                case '\f': b.append("\\f"); break;
                default:
                    if (c < 0x20 || c == 0x7f) {
                        b.append(String.format("\\u%04x", (int) c));
                    } else {
                        b.append(c);
                    }
            }
        }
        b.append('"');
        return b.toString();
    }

    static String hex(Address a) {
        return a == null ? "null" : ("0x" + Long.toHexString(a.getOffset()));
    }

    static String hex(long v) {
        return "0x" + Long.toHexString(v);
    }

    static Writer open(String path) throws Exception {
        return new BufferedWriter(new OutputStreamWriter(new FileOutputStream(path), StandardCharsets.UTF_8), 1 << 20);
    }

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args == null || args.length < 1) {
            printerr("Usage: ExportDerived.java <out-dir>");
            return;
        }
        File outDir = new File(args[0]);
        outDir.mkdirs();
        long t0 = System.currentTimeMillis();
        println("ExportDerived: start");

        // memory blocks
        Writer mw = open(new File(outDir, "memory_blocks.json").getPath());
        mw.write("{\n");
        mw.write("  \"program\": " + jstr(currentProgram.getName()) + ",\n");
        mw.write("  \"language\": " + jstr(currentProgram.getLanguageID().toString()) + ",\n");
        mw.write("  \"compiler\": " + jstr(currentProgram.getCompilerSpec().getCompilerSpecID().toString()) + ",\n");
        mw.write("  \"image_base\": " + jstr(hex(currentProgram.getImageBase())) + ",\n");
        mw.write("  \"blocks\": [\n");
        MemoryBlock[] blocks = currentProgram.getMemory().getBlocks();
        for (int i = 0; i < blocks.length; i++) {
            MemoryBlock b = blocks[i];
            mw.write("    {\"name\":" + jstr(b.getName()) +
                    ",\"start\":\"" + hex(b.getStart()) + "\"" +
                    ",\"end\":\"" + hex(b.getEnd()) + "\"" +
                    ",\"size\":" + b.getSize() +
                    ",\"initialized\":" + b.isInitialized() +
                    ",\"execute\":" + b.isExecute() +
                    ",\"read\":" + b.isRead() + ",\"write\":" + b.isWrite() + "}" +
                    (i + 1 < blocks.length ? "," : "") + "\n");
        }
        mw.write("  ]\n}\n");
        mw.close();

        // functions + call edges
        Writer fw = open(new File(outDir, "functions.jsonl").getPath());
        Writer cw = open(new File(outDir, "call_edges.jsonl").getPath());
        FunctionManager fm = currentProgram.getFunctionManager();
        long funcCount = 0, thunkCount = 0, externalCount = 0, callEdgeCount = 0, funcsWithEdges = 0;
        long twoG = 0x80000000L;
        for (Function f : fm.getFunctions(true)) {
            if (f.isExternal()) {
                externalCount++;
                continue;
            }
            Address entry = f.getEntryPoint();
            long size = f.getBody().getNumAddresses();
            String name = f.getName();
            Namespace ns = f.getParentNamespace();
            String nsName = (ns == null) ? "" : ns.getName(true);
            if ("Global".equals(nsName)) nsName = "";
            boolean thunk = f.isThunk();
            if (thunk) thunkCount++;
            boolean noReturn = f.hasNoReturn();
            fw.write("{\"a\":\"" + hex(entry) + "\",\"n\":" + jstr(name) + ",\"ns\":" + jstr(nsName) +
                     ",\"s\":" + size + ",\"t\":" + (thunk ? 1 : 0) + ",\"nr\":" + (noReturn ? 1 : 0) + "}\n");
            funcCount++;

            Set<Function> callees = f.getCalledFunctions(getMonitor());
            if (callees != null && !callees.isEmpty()) {
                List<String> inText = new ArrayList<>();
                List<String> extNames = new ArrayList<>();
                for (Function c : callees) {
                    if (c == null) continue;
                    if (c.isExternal()) {
                        String cn = c.getName();
                        if (cn != null && !cn.isEmpty()) extNames.add(cn);
                    } else {
                        long off = c.getEntryPoint().getOffset();
                        inText.add("0x" + Long.toHexString(off));
                    }
                }
                if (!inText.isEmpty() || !extNames.isEmpty()) {
                    Collections.sort(inText);
                    Collections.sort(extNames);
                    funcsWithEdges++;
                    callEdgeCount += inText.size();
                    cw.write("{\"a\":\"" + hex(entry) + "\",\"c\":[");
                    for (int i = 0; i < inText.size(); i++) {
                        if (i > 0) cw.write(",");
                        cw.write("\"" + inText.get(i) + "\"");
                    }
                    cw.write("],\"x\":[");
                    for (int i = 0; i < extNames.size(); i++) {
                        if (i > 0) cw.write(",");
                        cw.write(jstr(extNames.get(i)));
                    }
                    cw.write("]}\n");
                }
            }
        }
        fw.close();
        cw.close();
        println("ExportDerived: functions=" + funcCount + " thunks=" + thunkCount + " ext=" + externalCount +
                " edges=" + callEdgeCount + " t=" + (System.currentTimeMillis() - t0) + "ms");

        // strings and incoming references
        Writer sw = open(new File(outDir, "strings.jsonl").getPath());
        ReferenceManager rm = currentProgram.getReferenceManager();
        Listing listing = currentProgram.getListing();
        long strCount = 0, strWithRefs = 0, refCount = 0;
        int maxValue = 4096;
        for (Data d : listing.getDefinedData(true)) {
            if (d == null) continue;
            if (!d.hasStringValue()) continue;
            Object v = d.getValue();
            if (!(v instanceof String)) continue;
            String s = (String) v;
            if (s.isEmpty()) continue;
            // skip strings in debug/other non-loaded blocks
            MemoryBlock mb = currentProgram.getMemory().getBlock(d.getAddress());
            if (mb == null || !mb.isInitialized()) continue;
            boolean truncated = false;
            if (s.length() > maxValue) { s = s.substring(0, maxValue); truncated = true; }
            Address da = d.getAddress();
            List<String> refs = new ArrayList<>();
            ReferenceIterator it = rm.getReferencesTo(da);
            while (it.hasNext()) {
                Reference r = it.next();
                if (r == null) continue;
                Address from = r.getFromAddress();
                if (from == null) continue;
                Function cf = fm.getFunctionContaining(from);
                String type = r.getReferenceType() == null ? "" : r.getReferenceType().getName();
                refs.add("[\"" + hex(from) + "\",\"" + (cf == null ? "" : hex(cf.getEntryPoint())) + "\",\"" + type + "\"]");
            }
            refCount += refs.size();
            if (!refs.isEmpty()) strWithRefs++;
            strCount++;
            sw.write("{\"a\":\"" + hex(da) + "\",\"dt\":" + jstr(d.getDataType().getName()) +
                     ",\"v\":" + jstr(s) + (truncated ? ",\"tr\":1" : "") + ",\"r\":[");
            for (int i = 0; i < refs.size(); i++) {
                if (i > 0) sw.write(",");
                sw.write(refs.get(i));
            }
            sw.write("]}\n");
        }
        sw.close();
        println("ExportDerived: strings=" + strCount + " referenced=" + strWithRefs + " refs=" + refCount +
                " t=" + (System.currentTimeMillis() - t0) + "ms");

        // summary
        Writer sum = open(new File(outDir, "export_summary.json").getPath());
        sum.write("{\n");
        sum.write("  \"program\": " + jstr(currentProgram.getName()) + ",\n");
        sum.write("  \"functions\": " + funcCount + ",\n");
        sum.write("  \"thunks\": " + thunkCount + ",\n");
        sum.write("  \"external_functions\": " + externalCount + ",\n");
        sum.write("  \"call_edges\": " + callEdgeCount + ",\n");
        sum.write("  \"functions_with_call_edges\": " + funcsWithEdges + ",\n");
        sum.write("  \"strings\": " + strCount + ",\n");
        sum.write("  \"strings_with_refs\": " + strWithRefs + ",\n");
        sum.write("  \"string_refs\": " + refCount + ",\n");
        sum.write("  \"elapsed_ms_export\": " + (System.currentTimeMillis() - t0) + "\n");
        sum.write("}\n");
        sum.close();
        println("ExportDerived: done in " + (System.currentTimeMillis() - t0) + "ms");
    }
}
