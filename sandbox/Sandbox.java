/*
 * Sandbox.java
 *
 * Extended sandbox launcher: starts the NINE interpreter in a temporary
 * working directory and provides a small in-memory register store (slots
 * $01..$05). External clients may connect to the external writer port and
 * issue REPLACE commands for addresses 02..05. The child interpreter is
 * given an authentication token (via env) that allows it to read slots by
 * connecting to the same port and requesting GET commands.
 *
 * Security model:
 * - External writers do not receive application data back (server does not
 *   send application responses to unauthenticated clients). They can only
 *   issue REPLACE <addr> <value> commands.
 * - The sandbox generates a secret token and passes it to the child as
 *   environment variable NINE_IPC_TOKEN. Readers (the child) must present
 *   this token as the first line to authenticate and may then issue GET
 *   commands.
 * - Only addresses 02..05 are replaceable by external writers. Address 01
 *   is initialized to "NINE" and is immutable from external clients.
 * - Values are limited and sanitized: max 256 characters, printable ASCII
 *   only (tab/newline disallowed). Very strict parsing.
 *
 * Note: This is a best-effort Java-level protection layer. It is NOT a
 * replacement for containers or kernel-level sandboxing.
 */

import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.security.SecureRandom;
import java.util.*;
import java.util.concurrent.*;

public class Sandbox {
    private static final long DEFAULT_TIMEOUT_SEC = 30;
    private static final int MAX_VALUE_LEN = 256;

    // Register store keys 1..5; slot 1 ($01) is starter string and immutable by external writers
    private final String[] slots = new String[6];
    private final ServerSocket serverSocket;
    private final String authToken;

    private Sandbox() throws IOException {
        // Initialize slots
        slots[1] = "NINE"; // $01 starter string
        for (int i = 2; i <= 5; i++) slots[i] = "";

        // Create server socket on localhost with ephemeral port
        serverSocket = new ServerSocket(0, 50, InetAddress.getByName("127.0.0.1"));

        // Generate auth token
        authToken = generateToken();
    }

    private String generateToken() {
        SecureRandom rnd = new SecureRandom();
        byte[] b = new byte[16];
        rnd.nextBytes(b);
        StringBuilder sb = new StringBuilder();
        for (byte x : b) sb.append(String.format("%02x", x));
        return sb.toString();
    }

    public void startExternalListener() {
        Thread t = new Thread(() -> {
            while (!serverSocket.isClosed()) {
                try {
                    final Socket s = serverSocket.accept();
                    // Handle quickly in thread pool
                    handleConnection(s);
                } catch (IOException e) {
                    // socket closed or error
                    break;
                }
            }
        });
        t.setDaemon(true);
        t.start();
    }

    private final ExecutorService connPool = Executors.newCachedThreadPool();

    private void handleConnection(Socket s) {
        connPool.submit(() -> {
            try {
                s.setSoTimeout(5000);
                BufferedReader br = new BufferedReader(new InputStreamReader(s.getInputStream(), "UTF-8"));
                // First line could be token (for readers) or a command (for writers)
                String first = br.readLine();
                if (first == null) {
                    s.close();
                    return;
                }
                if (first.trim().equals(authToken)) {
                    // Authenticated reader: allow GET commands and send responses
                    handleAuthenticatedReader(br, s);
                } else {
                    // Treat first line as a command for unauthenticated writer
                    // Writers are not given responses by design; we will not write back
                    handleWriterCommand(first);
                    String line;
                    while ((line = br.readLine()) != null) {
                        handleWriterCommand(line);
                    }
                    // Close connection without sending app data
                    s.close();
                }
            } catch (IOException e) {
                try { s.close(); } catch (IOException ignored) {}
            }
        });
    }

    private void handleAuthenticatedReader(BufferedReader br, Socket s) {
        try {
            BufferedWriter bw = new BufferedWriter(new OutputStreamWriter(s.getOutputStream(), "UTF-8"));
            String line;
            while ((line = br.readLine()) != null) {
                line = line.trim();
                if (line.length() == 0) continue;
                // Support: GET <addr> and GETALL
                if (line.equalsIgnoreCase("GETALL")) {
                    // respond with lines of the form: ADDR <addr> <value>
                    for (int i = 1; i <= 5; i++) {
                        String v = sanitizeForOutput(slots[i]);
                        bw.write(String.format("ADDR %02d %s\n", i, v));
                    }
                    bw.flush();
                } else if (line.startsWith("GET ")) {
                    String[] parts = line.split(" ", 2);
                    if (parts.length < 2) {
                        bw.write("ERR missing address\n"); bw.flush(); continue;
                    }
                    String addrStr = parts[1].trim();
                    int addr = parseAddr(addrStr);
                    if (addr < 1 || addr > 5) {
                        bw.write("ERR invalid address\n"); bw.flush(); continue;
                    }
                    String v = sanitizeForOutput(slots[addr]);
                    bw.write("OK " + v + "\n");
                    bw.flush();
                } else if (line.equalsIgnoreCase("QUIT")) {
                    break;
                } else {
                    bw.write("ERR unknown\n"); bw.flush();
                }
            }
            s.close();
        } catch (IOException e) {
            try { s.close(); } catch (IOException ignored) {}
        }
    }

    private void handleWriterCommand(String cmdLine) {
        // Commands: REPLACE <addr> <value>
        if (cmdLine == null) return;
        String line = cmdLine.trim();
        if (line.length() == 0) return;
        String[] parts = line.split(" ", 3);
        if (parts.length < 3) return; // malformed: ignore silently
        String cmd = parts[0].toUpperCase();
        if (!cmd.equals("REPLACE")) return; // ignore
        int addr;
        try {
            addr = parseAddr(parts[1]);
        } catch (NumberFormatException e) {
            return;
        }
        if (addr == 1) return; // external writers cannot replace $01
        if (addr < 2 || addr > 5) return;
        String value = parts[2];
        // Sanitize value: printable ASCII and length limit
        if (!isPrintableASCII(value)) return;
        if (value.length() > MAX_VALUE_LEN) return;
        synchronized (slots) {
            slots[addr] = value;
        }
    }

    private int parseAddr(String s) throws NumberFormatException {
        s = s.trim();
        // Accept forms: 02 or $02 or 2
        if (s.startsWith("$")) s = s.substring(1);
        return Integer.parseInt(s);
    }

    private boolean isPrintableASCII(String s) {
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c < 0x20 || c > 0x7E) return false;
        }
        return true;
    }

    private String sanitizeForOutput(String s) {
        if (s == null) return "";
        // Replace any CR/LF with spaces (shouldn't happen because writers are sanitized)
        return s.replace('\n',' ').replace('\r',' ');
    }

    public int getPort() { return serverSocket.getLocalPort(); }
    public String getAuthToken() { return authToken; }

    private void runChildProcess(String pythonPath, Path workDir, String script, String[] extraArgs, long timeoutSec, Set<String> allowedEnv) throws Exception {
        List<String> cmd = new ArrayList<String>();
        cmd.add(pythonPath);
        if (script != null && script.length() > 0) cmd.add(script);
        Collections.addAll(cmd, extraArgs);

        ProcessBuilder pb = new ProcessBuilder(cmd);
        pb.directory(workDir.toFile());

        Map<String,String> env = pb.environment();
        env.clear();
        // expose minimal environment: PYTHONPATH pointing to repo lib so child can import nine_ipc
        Path repoRoot = findRepoRoot(Paths.get(System.getProperty("user.dir"))); // fallback
        if (repoRoot == null) repoRoot = Paths.get(".").toRealPath();
        String libPath = repoRoot.resolve("lib").toString();
        env.put("PYTHONPATH", libPath);
        // Provide IPC connection info to child through env
        env.put("NINE_IPC_PORT", Integer.toString(getPort()));
        env.put("NINE_IPC_TOKEN", getAuthToken());

        // Bring through allowed env variables from the parent process
        Map<String,String> sysenv = System.getenv();
        for (String k : allowedEnv) {
            if (sysenv.containsKey(k)) env.put(k, sysenv.get(k));
        }

        pb.redirectInput(ProcessBuilder.Redirect.PIPE);
        pb.redirectOutput(ProcessBuilder.Redirect.PIPE);
        pb.redirectError(ProcessBuilder.Redirect.PIPE);

        System.err.println("[sandbox] running command: " + String.join(" ", cmd));
        System.err.println("[sandbox] IPC port=" + getPort() + " token=" + getAuthToken());
        final Process proc = pb.start();

        ExecutorService io = Executors.newFixedThreadPool(2);
        io.submit(() -> copyStream(proc.getInputStream(), System.out));
        io.submit(() -> copyStream(proc.getErrorStream(), System.err));

        ScheduledExecutorService ses = Executors.newSingleThreadScheduledExecutor();
        final Runnable killer = () -> {
            System.err.println("[sandbox] Timeout reached (" + timeoutSec + "s). Destroying process.");
            proc.destroyForcibly();
        };
        final ScheduledFuture<?> killFuture = ses.schedule(killer, timeoutSec, TimeUnit.SECONDS);

        int exitCode;
        try {
            exitCode = proc.waitFor();
            killFuture.cancel(false);
        } finally {
            ses.shutdownNow();
            io.shutdownNow();
            connPool.shutdownNow();
            try { serverSocket.close(); } catch (IOException ignored) {}
        }

        System.err.println("[sandbox] child exited with code: " + exitCode);
        System.exit(exitCode);
    }

    private static void copyStream(InputStream in, PrintStream out) {
        try {
            BufferedInputStream bis = new BufferedInputStream(in);
            byte[] buf = new byte[8192];
            int r;
            while ((r = bis.read(buf)) != -1) {
                out.write(buf, 0, r);
                out.flush();
            }
        } catch (IOException ignored) {}
    }

    private static Path findRepoRoot(Path path) {
        Path cur = path;
        try {
            while (cur != null) {
                if (Files.exists(cur.resolve(".git")) || Files.exists(cur.resolve("README")) || Files.exists(cur.resolve("README.md")))
                    return cur;
                cur = cur.getParent();
            }
        } catch (Exception e) {}
        return null;
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            System.err.println("Usage: java Sandbox --python <path-to-python-bin> [--script <path>] [--timeout-sec N] [--allow-env VAR1,VAR2] [-- <args>]");
            System.exit(2);
        }

        String pythonBin = null;
        String script = null;
        long timeoutSec = DEFAULT_TIMEOUT_SEC;
        Set<String> allowedEnv = new HashSet<String>();
        List<String> extra = new ArrayList<String>();

        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--python": pythonBin = args[++i]; break;
                case "--script": script = args[++i]; break;
                case "--timeout-sec": timeoutSec = Long.parseLong(args[++i]); break;
                case "--allow-env":
                    String[] vars = args[++i].split(",");
                    for (String v : vars) if (!v.isEmpty()) allowedEnv.add(v);
                    break;
                case "--":
                    for (int j = i+1; j < args.length; j++) extra.add(args[j]);
                    i = args.length;
                    break;
                default:
                    System.err.println("Unknown option: " + args[i]);
                    System.exit(2);
            }
        }

        if (pythonBin == null) {
            System.err.println("--python required"); System.exit(2);
        }

        Path pythonPath = Paths.get(pythonBin).toRealPath().normalize();
        if (!Files.isRegularFile(pythonPath) || !Files.isExecutable(pythonPath)) {
            System.err.println("Python binary not found or not executable: " + pythonPath);
            System.exit(3);
        }

        // create sandbox and start listener
        Sandbox sb = new Sandbox();
        sb.startExternalListener();

        // create workdir
        Path workDir = Files.createTempDirectory("nine-sandbox-");
        try {
            Files.setPosixFilePermissions(workDir, PosixFilePermissions.fromString("rwx------"));
        } catch (UnsupportedOperationException ignored) {}

        sb.runChildProcess(pythonPath.toString(), workDir, script, extra.toArray(new String[0]), timeoutSec, allowedEnv);
    }
}
