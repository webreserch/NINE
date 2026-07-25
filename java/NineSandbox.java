public class NineSandbox {
    static {
        System.loadLibrary("nine");
    }

    /**
     * Write `len` bytes from data[] into sandbox `sid` starting at offset 0 in the sandbox.
     * Note: per-call limit is 4 MiB; writes beyond that will return error.
     */
    public static native int writeSandbox(int sid, byte[] data, int off, int len);

    /**
     * Read `len` bytes from sandbox `sid` into dest[] starting at offset 0 in the sandbox.
     */
    public static native int readSandbox(int sid, byte[] dest, int off, int len);

    public static native int saveSandbox(int sid, String path);
    public static native int loadSandbox(int sid, String path);
}
