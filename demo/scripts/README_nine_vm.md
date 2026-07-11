Demo and quick-start for the NINE VM prototype

Files added:
- doc/memory_spec.md   -- specification and examples for the NINE memory/command syntax
- demo/scripts/nine_vm.py -- a small Python3 prototype interpreter implementing the commands

Quick examples (run in repository root):

1) Start REPL
   python3 demo/scripts/nine_vm.py

2) Run a short command file (commands.txt):
   NINE;
   WRITE([$01], $02);
   REPLACE([$10], { $AA $BB $CC });
   DUMP([$00], 32);

   python3 demo/scripts/nine_vm.py commands.txt

Notes:
- The prototype uses a single flat 256-byte memory. Address $00 is initialized to the NINE marker (0x09). User addresses start at $01 for data.
- Commands must end with a semicolon. Tags such as ::sandbox and ::everything are recognized but are implemented in the prototype as follows:
  - ::sandbox creates/uses a sandbox copy of main memory; changes in the sandbox do not affect main memory.
  - ::everything is supported syntactically; for the prototype it simply runs the operation on the chosen instance across the requested addresses.

If you want, I can now:
- adjust grammar (for example require addresses to always use [$..] inside parentheses),
- make ::everything apply per the exact semantics you want (across multiple instances, or emulated 'apply only to interpreter memory'),
- implement unit tests or CI checks, or commit changes on a separate branch instead of main.
