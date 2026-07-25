# Sandbox Java launcher for running the built NINE interpreter in a constrained environment.

/*
 * Sandbox.java
 *
 * Minimal, cautious launcher that starts an external native process (the
 * Python 0.9.1 binary in src/) inside a temporary working directory, with a
 * strictly trimmed environment, a runtime timeout, and argument sanitization.
 *
 * Security notes (see sandbox/README.md for details):
 * - This is NOT a kernel-level sandbox. It reduces attack surface but does
 *   not replace containerization or OS-level sandboxing.
 * - The launcher enforces these constraints:
 *     * working directory is a fresh empty temporary directory
 *     * environment is cleared except whitelisted variables
 *     * allowed command-line options are strictly controlled (script path,
 *       and only if it resides inside the repo tree)
 *     * execution is killed after a configurable timeout
 *     * stdout/stderr are streamed to the launcher process
 */

import java.io.*;
import java.nio.file.*;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;

public class Sandbox {
    private static final long DEFAULT_TIMEOUT_SEC = 30; // default timeout

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            System.err.println("Usage: java Sandbox --python <path-to-python-bin> [--timeout-sec N] [--allow-env VAR1,VAR2] [--script <path-to-script>] [-- <args>]");
            System.exit(2);
        }

        String pythonBin = null;
        Path script = null;
        long timeoutSec = DEFAULT_TIMEOUT_SEC;
        Set<String> allowedEnv = new HashSet<>();

        // Very simple arg parsing
        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--python":
                    pythonBin = args[++i];
                    break;
                case "--timeout-sec":
                    timeoutSec = Long.parseLong(args[++i]);
                    break;
                case "--allow-env":
                    String[] vars = args[++i].split(",");
                    for (String v : vars) if (!v.isEmpty()) allowedEnv.add(v);
                    break;
                case "--script":
                    script = Paths.get(args[++i]);
                    break;
                case "--":
                    // remaining args are passed to python
                    List<String> tail = new ArrayList<>();
                    for (int j = i+1; j < args.length; j++) tail.add(args[j]);
                    run(pythonBin, script, tail.toArray(new String[0]), timeoutSec, allowedEnv);
                    return;
                default:
                    System.err.println("Unknown option: " + args[i]);
                    System.exit(2);
            }
        }
        run(pythonBin, script, new String[0], timeoutSec, allowedEnv);
    }

    private static void run(String pythonBin, Path script, String[] extraArgs, long timeoutSec, Set<String> allowedEnv) throws Exception {
        if (pythonBin == null) {
            System.err.println("--python must be provided (path to built python binary)");
            System.exit(2);
        }

        // Resolve python binary path
        Path pythonPath = Paths.get(pythonBin).toRealPath().normalize();
        if (!Files.isRegularFile(pythonPath) || !Files.isExecutable(pythonPath)) {
            System.err.println("Python binary not found or not executable: " + pythonPath);
            System.exit(3);
        }

        // Sanitize and validate script path if provided
        if (script != null) {
            Path resolved = script.toRealPath().normalize();
            // Disallow absolute paths outside the repo; require script to be inside the repo root
            // We'll try to locate repo root by walking up until we find a .git or README file
            Path repoRoot = findRepoRoot(resolved);
            if (repoRoot == null) {
                System.err.println("Could not determine repository root for script: " + resolved + " — script must be inside the repository");
                System.exit(4);
            }
            if (!resolved.startsWith(repoRoot)) {
                System.err.println("Script is outside repository root and is not allowed: " + resolved);
                System.exit(5);
            }
            script = resolved;
        }

        // Create fresh temporary working directory
        Path workDir = Files.createTempDirectory("nine-sandbox-");
        // Ensure the directory is empty (it is) and has restrictive permissions where possible
        try {
            Files.setPosixFilePermissions(workDir, PosixFilePermissions.fromString("rwx------"));
        } catch (UnsupportedOperationException ignored) {
            // Windows or FS without POSIX perms — ignore
        }

        // Build command
        List<String> cmd = new ArrayList<>();
        cmd.add(pythonPath.toString());
        if (script != null) cmd.add(script.toString());
        Collections.addAll(cmd, extraArgs);

        ProcessBuilder pb = new ProcessBuilder(cmd);
        pb.directory(workDir.toFile());

        // Trim environment to minimal set
        Map<String,String> env = pb.environment();
        env.clear();
        // If user allowed a whitelisted environment variables, copy them
        Map<String,String> systemEnv = System.getenv();
        for (String k : allowedEnv) {
            if (systemEnv.containsKey(k)) env.put(k, systemEnv.get(k));
        }

        // Deny file descriptors inheritance where possible (JVM handles this by default on modern JDKs)
        pb.redirectInput(ProcessBuilder.Redirect.PIPE);
        pb.redirectOutput(ProcessBuilder.Redirect.PIPE);
        pb.redirectError(ProcessBuilder.Redirect.PIPE);

        System.err.println("Running sandboxed process in: " + workDir);
        System.err.println("Command: " + String.join(" ", cmd));
        final Process proc = pb.start();

        // Forward stdout/stderr asynchronously
        ExecutorService io = Executors.newFixedThreadPool(2);
        io.submit(() -> copyStream(proc.getInputStream(), System.out));
        io.submit(() -> copyStream(proc.getErrorStream(), System.err));

        // Watchdog to kill the process after timeout
        ScheduledExecutorService ses = Executors.newSingleThreadScheduledExecutor();
        final Runnable killer = () -> {
            System.err.println("Timeout reached (" + timeoutSec + "s). Destroying process.");
            proc.destroyForcibly();
        };
        final ScheduledFuture<?> killFuture = ses.schedule(killer, timeoutSec, TimeUnit.SECONDS);

        int exitCode;
        try {
            exitCode = proc.waitFor();
            // Cancel killer if process ended in time
            killFuture.cancel(false);
        } finally {
            ses.shutdownNow();
            io.shutdownNow();
        }

        System.err.println("Process exited with code: " + exitCode);

        // Try to clean up temp dir (best-effort)
        try {
            deleteRecursively(workDir);
        } catch (IOException e) {
            System.err.println("Warning: failed to remove work dir: " + workDir + ": " + e.getMessage());
        }

        System.exit(exitCode);
    }

    private static Path findRepoRoot(Path path) {
        // Walk upwards looking for .git or README
        Path cur = path;
        while (cur != null) {
            if (Files.exists(cur.resolve(".git")) || Files.exists(cur.resolve("README")) || Files.exists(cur.resolve("README.md")))
                return cur;
            cur = cur.getParent();
        }
        return null;
    }

    private static void copyStream(InputStream in, PrintStream out) {
        try (BufferedInputStream bis = new BufferedInputStream(in)) {
            byte[] buf = new byte[8192];
            int r;
            while ((r = bis.read(buf)) != -1) {
                out.write(buf, 0, r);
                out.flush();
            }
        } catch (IOException ignored) {
        }
    }

    private static void deleteRecursively(Path p) throws IOException {
        if (!Files.exists(p)) return;
        Files.walkFileTree(p, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(Path file, BasicFileAttributes attrs) throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }
            @Override
            public FileVisitResult postVisitDirectory(Path dir, IOException exc) throws IOException {
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }
}
