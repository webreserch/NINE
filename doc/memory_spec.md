# NINE memory and command specification

This document specifies the initial design for the NINE memory/address syntax and the command grammar used by the prototype interpreter (demo/scripts/nine_vm.py).

Overview
- NINE starter byte: a fixed starter byte placed at address $00 with value 0x09. This marks the repository as the original NINE v2.1 signature.
- Unified memory: the VM exposes a single flat address space (no separated RAM/VRAM/PROG regions from the user's perspective). Addresses are byte-addressable and written in hex with a $ prefix (e.g. $00, $0F, $10). User-accessible addresses start at $01; $00 is reserved for the NINE marker.
- Addresses and bytes grow in hex (after $0F comes $10, $11, ...).

Literals and delimiters
- Addresses: written as $HEX (case-insensitive), optionally wrapped in square-brackets if used inside parentheses: [$1A].
- Strings: single quotes: 'hello'
- Booleans: angle brackets: <true> or <false>
- Numbers: bare decimal or hex with $ prefix for addresses/bytes
- Code/structures (multi-byte structures for REPLACE): braces { ... }
- Every command MUST end with a semicolon `;`.
- Tags (qualifiers) appear immediately before the terminating semicolon, e.g. WRITE([$02], $FF) ::sandbox;

Tags
- ::sandbox
  - Commands tagged with ::sandbox operate on an isolated sandbox memory instance. Sandbox memory can read and write its own content but cannot read or write the external/main memory. The interpreter (the host VM process) may only write to the sandbox, not read sandbox content unless the command explicitly requests a sandbox read through the sandbox command forms documented here.
  - Sandbox behavior is isolated for testing: changes made in the sandbox do not affect main memory.
- ::everything
  - When present, the operation applies to every address in the targeted memory instance (for the sandbox it affects all addresses in that sandbox; for the main memory it affects all addresses there). Per user request, ::everything affects only the target instance (it does not affect machine state outside the instance itself).

Commands (prototype)
- NINE;
  - Place the starter byte (0x09) at address $00. This is a single-argument command (no parentheses required).
  - Example: NINE;

- WRITE([$addr], $byte) ::tags;
  - Write a single byte into address `$addr`.
  - Parentheses are mandatory for argument lists. Addresses should be written in [$HEX] form when inside parentheses. The byte may be a single $HEX literal.
  - Example: WRITE([$02], $FF) ::sandbox;

- REPLACE([$addr], { $AA $BB $CC }) ::tags;
  - Overwrite consecutive addresses starting at `$addr` with the given byte sequence. The byte-sequence is given inside braces and is written as hex bytes separated by spaces.
  - Example: REPLACE([$10], { $AA $BB $CC }) ::everything;

- TERMINATE([$addr]) ::tags;
  - Clears the byte at `$addr` to $00.
  - Example: TERMINATE([$20]) ::everything;

- DUMP([$start], $length) ::tags;
  - Helper command supported by the prototype to print a hex dump from $start for $length bytes. Useful for testing.
  - Example: DUMP([$00], 16);

Behavioral notes
- Termination semantics: TERMINATE([$addr]) sets the specified address to $00 (clearing it), never deallocates memory; it simply writes value 0x00.
- REPLACE semantics: multi-byte sequences overwrite consecutive addresses. If the sequence runs past the VM memory limit an error is returned.
- The interpreter will enforce the rule: the interpreter itself can only write to the sandbox (e.g., create sandboxed states) but will not read sandbox memory by default. The sandbox may read/write its own memory. In the prototype this is represented by separate memory arrays and by access checks.

Examples
- NINE;
- WRITE([$01], $02);
- WRITE([$02], $05) ::sandbox;
- REPLACE([$10], { $01 $02 $03 }) ::everything;
- TERMINATE([$02]);

This spec accompanies a small prototype (demo/scripts/nine_vm.py) that implements the above commands and semantics so you can test the behavior in a sandboxed environment.
