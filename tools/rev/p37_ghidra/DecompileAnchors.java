// DecompileAnchors.java - targeted decompilation of selected anchors from an
// imported (optionally unanalysed) PE program. No original bytes are emitted.
// Usage: DecompileAnchors.java <targets.tsv> <out-dir>
// targets.tsv: key<TAB>name<TAB>address_hex
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class DecompileAnchors extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 2) { println("usage: targets.tsv outdir"); return; }
        File tsv = new File(args[0]);
        File outDir = new File(args[1]);
        outDir.mkdirs();
        List<String[]> rows = new ArrayList<>();
        try (BufferedReader br = new BufferedReader(new FileReader(tsv))) {
            String line;
            while ((line = br.readLine()) != null) {
                if (line.trim().isEmpty() || line.startsWith("#")) continue;
                String[] p = line.split("\t");
                if (p.length >= 3) rows.add(p);
            }
        }
        DecompInterface di = new DecompInterface();
        di.toggleCCode(true);
        di.toggleSyntaxTree(true);
        di.openProgram(currentProgram);
        AddressFactory af = currentProgram.getAddressFactory();
        FunctionManager fm = currentProgram.getFunctionManager();
        StringBuilder manifest = new StringBuilder("key\tname\taddress\tstatus\tfile\n");
        for (String[] r : rows) {
            String key = r[0], name = r[1], addrStr = r[2].replace("0x", "").replace("0X", "");
            Address a = af.getAddress(addrStr);
            String status = "ok";
            String out = "";
            try {
                Function f = fm.getFunctionAt(a);
                if (f == null) {
                    DisassembleCommand dc = new DisassembleCommand(a, null, false);
                    dc.applyTo(currentProgram, monitor);
                    CreateFunctionCmd cf = new CreateFunctionCmd(a);
                    cf.applyTo(currentProgram, monitor);
                    f = fm.getFunctionAt(a);
                }
                if (f == null) { status = "no_function"; }
                else {
                    DecompileResults res = di.decompileFunction(f, 60, monitor);
                    if (res.decompileCompleted()) out = res.getDecompiledFunction().getC();
                    else status = "decompile_failed:" + res.getErrorMessage();
                }
            } catch (Throwable t) {
                status = "error:" + t;
            }
            File of = new File(outDir, key + ".c");
            try (Writer w = new OutputStreamWriter(new FileOutputStream(of), StandardCharsets.UTF_8)) {
                w.write("// key=" + key + " name=" + name + " addr=" + r[2] + " status=" + status + "\n");
                w.write(out);
            }
            manifest.append(key).append('\t').append(name).append('\t').append(r[2]).append('\t').append(status).append('\t').append(of.getPath()).append('\n');
        }
        try (Writer w = new OutputStreamWriter(new FileOutputStream(new File(outDir, "manifest.tsv")), StandardCharsets.UTF_8)) { w.write(manifest.toString()); }
        println("DecompileAnchors done: " + rows.size());
    }
}
