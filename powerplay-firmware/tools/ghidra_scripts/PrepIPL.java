// Pre-script for the IPL stage (position-independent; analysed at base 0).
// Entry is A32 at 0 and branches (blx) into Thumb main at 0xE00.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.lang.Register;
import java.math.BigInteger;

public class PrepIPL extends GhidraScript {
    @Override
    public void run() throws Exception {
        Address z = toAddr(0);
        createFunction(z, "ipl_entry");
        disassemble(z);
        Register tm = currentProgram.getRegister("TMode");
        Address m = toAddr(0xE00);
        currentProgram.getProgramContext().setValue(tm, m, m, BigInteger.ONE);
        disassemble(m);
        createFunction(m, "ipl_main");
        println("PrepIPL done");
    }
}
