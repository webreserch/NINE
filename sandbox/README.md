Extended notes: The Sandbox now implements a small register store and an authenticated read channel for the child.

How it works now:
- Sandbox.java starts an internal server on localhost (ephemeral port). It prints the IPC port and auth token to stderr when launching the child.
- External writers may connect and issue lines like: REPLACE 02 HelloWorld
  - Only addresses 02..05 are allowed to be replaced externally. $01 is immutable externally.
  - Values must be printable ASCII and <= 256 bytes.
  - The server does not send application responses to unauthenticated writers (one-way from the external writer perspective).
- The child (the NINE interpreter) is given two env vars: NINE_IPC_PORT and NINE_IPC_TOKEN.
  - A small module lib/nine_ipc.py (added) can be imported and used to read slots via the token.
  - Example demo is demo/nine_demo.py (written with older 0.9.1-style syntax where reasonable).

Example flow:
1) Build interpreter: cd src && make
2) Launch sandbox: ./sandbox/run_in_sandbox.sh --python src/python --script demo/nine_demo.py
   Sandbox prints IPC port and token to stderr. The child reads slots from the IPC server.
3) From another shell, write: ./sandbox/examples/external_write.sh <port> "REPLACE 02 hi"

Security reminder: This is Java-level enforced separation. For stronger guarantees run inside a container/VM.
