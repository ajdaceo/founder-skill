// Ghidra headless pre-script for raw PowerPlay app image (base 0x20008000).
// Seeds the reset vector as an entry point and enables aggressive code discovery.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import java.util.Map;

public class Prep extends GhidraScript {
    @Override
    public void run() throws Exception {
        setAnalysisOption(currentProgram, "ARM Aggressive Instruction Finder", "true");
        setAnalysisOption(currentProgram, "Decompiler Parameter ID", "false");
        Address base = toAddr(0x20008000L);
        // vector table: 8 x "ldr pc,[pc,#0x78]" -> literal pool at base+0x80
        for (int i = 0; i < 8; i++) {
            long tgt = getInt(base.add(0x80 + 4 * i)) & 0xffffffffL;
            Address a = toAddr(tgt & ~1L);
            if (currentProgram.getMemory().contains(a)) {
                createFunction(a, "vec_" + i);
                disassemble(a);
            }
        }
        // Seed every ARM prologue: push {...,lr} (0xe92d4xxx) and str lr,[sp,#-4]! (0xe52de004).
        // Much of the firmware is reached only through function-pointer state tables.
        ghidra.program.model.mem.Memory mem = currentProgram.getMemory();
        long size = mem.getBlocks()[0].getSize();
        int seeded = 0;
        for (long off = 0; off + 4 <= size; off += 4) {
            Address a = base.add(off);
            int w = mem.getInt(a);
            if ((w & 0xffff4000) == 0xe92d4000 || w == 0xe52de004) {
                if (getFunctionAt(a) == null && getInstructionAt(a) == null) {
                    disassemble(a);
                    if (createFunction(a, null) != null) seeded++;
                }
            }
        }
        println("Seeded prologue functions: " + seeded);
        createFunction(base, "reset_vectors");
        disassemble(base);
        println("Prep done");
    }
}
