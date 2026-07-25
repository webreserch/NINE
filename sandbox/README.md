# Sandbox README

This directory contains a minimal Java-based launcher intended to reduce the
risk of running the historical NINE (Python 0.9.1) interpreter on a host
machine. It is a defensive wrapper: it creates an empty temporary working
directory, trims the environment, imposes a runtime timeout, sanitizes the
script path, and streams stdout/stderr back to the launcher.

Important security notes
- This is NOT a kernel-level or VM-level sandbox. It does not prevent the
  executed binary from invoking syscalls that could impact the host if the
  binary runs native code (which the python binary does). For stronger
  isolation you MUST use OS-level sandboxing (Docker, Firejail, user namespaces,
  SELinux/AppArmor, or a VM).
- The launcher tries to be conservative: it rejects script paths that are
  outside the repository and clears the environment except for whitelisted
  variables. It enforces a hard timeout and uses a fresh empty working
  directory.

How to use
1. Build the python interpreter in src/ (see src/Makefile). The sandbox expects
   the interpreter binary to be the path you pass via --python.
2. Compile and run the launcher:

   ./sandbox/run_in_sandbox.sh --python ../src/python --script demo/sgi/gl/kites.py --timeout-sec 20

Options understood by the Java launcher
- --python <path>        (required) path to the built python binary
- --script <path>        (optional) script to run; must be inside the repo
- --timeout-sec <N>      (optional) kill the process after N seconds (default 30)
- --allow-env VAR1,VAR2  (optional) comma-separated env vars to allow through

Recommendations
- Use this launcher for a low-friction test run, but for any untrusted code or
  public-facing execution use containerization or a VM.
- If you are on Linux, consider using an unprivileged user namespace container
  and seccomp filters alongside this launcher for much stronger guarantees.
