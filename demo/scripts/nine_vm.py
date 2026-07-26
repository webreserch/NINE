#!/usr/bin/env python3
"""
Prototype NINE VM interpreter
- Supports commands: NINE; WRITE(...); REPLACE(...); TERMINATE(...); DUMP(...)
- Tag support: ::sandbox and ::everything (tags appear right before semicolon)
- Address syntax: $HEX (e.g. $01), inside parentheses addresses are typically written as [$01]
- Every command must end with a semicolon ';'

Usage:
  python3 nine_vm.py            # enters a simple REPL
  python3 nine_vm.py commands.txt  # run commands from a file

Notes on addressing:
- External addresses in the language start at $01. Internally memory is 0-based,
  so $01 maps to internal index 0.
- The starter byte at $01 is protected and cannot be overwritten by WRITE/REPLACE/TERMINATE.
- The ::everything tag exists to indicate broad permissions, but the starter byte ($01)
  remains protected in all cases. Operations using ::sandbox act only on sandbox memory
  and cannot affect the main instance or external resources.
"""
import re
import sys
from copy import deepcopy

MEMORY_SIZE = 0x100  # 256 bytes
NINE_BYTE = 0x09     # starter byte (stored at $01 externally, internal index 0)

class NineVMError(Exception):
    pass

class MemoryInstance:
    def __init__(self, size=MEMORY_SIZE):
        self.size = size
        # internal storage is 0-based; external addresses start at $01
        self.mem = bytearray([0x00]*size)

    def read_internal(self, idx):
        if not (0 <= idx < self.size):
            raise NineVMError(f"address out of range: {hex(idx+1)}")
        return self.mem[idx]

    def write_internal(self, idx, val):
        if not (0 <= idx < self.size):
            raise NineVMError(f"address out of range: {hex(idx+1)}")
        self.mem[idx] = val & 0xFF

    def dump(self, start_internal=0, length=16):
        end = min(self.size, start_internal+length)
        lines = []
        for i in range(start_internal, end, 16):
            chunk = self.mem[i:i+16]
            hexs = ' '.join(f"{b:02X}" for b in chunk)
            # show external address (1-based) when printing
            lines.append(f"${i+1:02X}: {hexs}")
        return '\n'.join(lines)

class NineVM:
    def __init__(self):
        # main instance and optional sandbox instances
        self.main = MemoryInstance()
        self.sandboxes = {}  # name -> MemoryInstance (unnamed single sandbox supported with key 'default')
        # initialize NINE starter byte at external $01 -> internal index 0
        self.main.write_internal(0, NINE_BYTE)

    def get_instance(self, tags):
        # returns (instance, instance_name, is_sandbox_flag)
        if '::sandbox' in tags:
            name = 'default'
            if name not in self.sandboxes:
                # sandbox starts as a copy of main
                self.sandboxes[name] = deepcopy(self.main)
            return self.sandboxes[name], name, True
        return self.main, 'main', False

    def parse_address(self, token):
        # token may be like $1A or [$1A]
        token = token.strip()
        token = token.strip('[]')
        if not token.startswith('$'):
            raise NineVMError(f"invalid address literal: {token}")
        try:
            raw = int(token[1:], 16)
        except ValueError:
            raise NineVMError(f"invalid hex address: {token}")
        if raw < 1:
            raise NineVMError(f"addresses start at $01; got: ${raw:02X}")
        # internal index is raw-1
        return raw

    def parse_byte(self, token):
        token = token.strip()
        if not token.startswith('$'):
            raise NineVMError(f"invalid byte literal: {token}")
        try:
            return int(token[1:], 16) & 0xFF
        except ValueError:
            raise NineVMError(f"invalid hex byte: {token}")

    def _check_protected(self, raw_addr):
        # raw_addr is external 1-based address
        # starter byte $01 is protected and cannot be modified
        if raw_addr == 1:
            raise NineVMError('starter byte $01 is protected and cannot be modified')

    def execute_line(self, line):
        # Remove comments and whitespace
        ln = line.split('#', 1)[0].strip()
        if not ln:
            return
        # Ensure trailing semicolon
        if not ln.endswith(';'):
            raise NineVMError('commands must end with a semicolon (;).')
        ln_body = ln[:-1].rstrip()
        # extract tags at end: tags start with :: and are right before semicolon
        tags = re.findall(r'::\w+', ln_body)
        # strip tags from body
        body = re.sub(r'::\w+', '', ln_body).strip()
        # simple dispatch by command name
        m = re.match(r'^(\w+)\s*(\(.*\))?$', body)
        if not m:
            raise NineVMError(f"cannot parse command: {body}")
        cmd = m.group(1).upper()
        args = m.group(2) or ''
        if cmd == 'NINE':
            # NINE; sets $01 to NINE_BYTE (starter)
            inst, name, is_sandbox = self.get_instance(tags)
            # always set internal index 0 (external $01)
            inst.write_internal(0, NINE_BYTE)
            print(f"[{name}] set $01 = NINE({NINE_BYTE:#04x})")
            return
        if cmd == 'WRITE':
            # WRITE([$addr], $BB)
            args_inner = args.strip('()')
            parts = [p.strip() for p in args_inner.split(',') if p.strip()]
            if len(parts) != 2:
                raise NineVMError('WRITE requires two arguments: address, byte')
            raw_addr = self.parse_address(parts[0])
            val = self.parse_byte(parts[1])
            inst, name, is_sandbox = self.get_instance(tags)
            # protected starter byte
            self._check_protected(raw_addr)
            # perform write (map to internal index)
            inst.write_internal(raw_addr-1, val)
            print(f"[{name}] WRITE {parts[0]} <- {parts[1]}")
            return
        if cmd == 'REPLACE':
            # REPLACE([$addr], { $AA $BB $CC })
            args_inner = args.strip('()')
            m2 = re.match(r'^(\[[^\]]+\])\s*,\s*\{([^}]*)\}$', args_inner)
            if not m2:
                raise NineVMError('REPLACE requires: ([$addr], { $AA $BB })')
            addr_tok = m2.group(1)
            seq_tok = m2.group(2).strip()
            raw_addr = self.parse_address(addr_tok)
            bytes_tokens = [t for t in seq_tok.split() if t.strip()]
            seq = [self.parse_byte(t) for t in bytes_tokens]
            inst, name, is_sandbox = self.get_instance(tags)
            # ensure none of the target addresses touch starter
            for i, _ in enumerate(seq):
                if raw_addr + i == 1:
                    raise NineVMError('replace would touch protected starter byte $01')
            for i, b in enumerate(seq):
                inst.write_internal((raw_addr-1) + i, b)
            print(f"[{name}] REPLACE at {addr_tok} with {len(seq)} byte(s)")
            return
        if cmd == 'TERMINATE':
            # TERMINATE([$addr]) -> write $00 (zero out)
            args_inner = args.strip('()')
            raw_addr = self.parse_address(args_inner)
            inst, name, is_sandbox = self.get_instance(tags)
            self._check_protected(raw_addr)
            inst.write_internal(raw_addr-1, 0x00)
            print(f"[{name}] TERMINATE ${raw_addr:02X} -> $00")
            return
        if cmd == 'DUMP':
            # DUMP([$start], $len) or DUMP([$start], N)
            args_inner = args.strip('()')
            parts = [p.strip() for p in args_inner.split(',') if p.strip()]
            if len(parts) != 2:
                raise NineVMError('DUMP requires two arguments: start, length')
            raw_start = self.parse_address(parts[0])
            # length may be decimal number or $HEX
            length_tok = parts[1]
            if length_tok.startswith('$'):
                length = int(length_tok[1:], 16)
            else:
                length = int(length_tok)
            inst, name, is_sandbox = self.get_instance(tags)
            print(f"[{name}] DUMP from {parts[0]} len {length}")
            print(inst.dump((raw_start-1), length))
            return
        raise NineVMError(f"unknown command: {cmd}")

    def run_repl(self):
        print("NINE VM prototype. Type commands ending with a semicolon (;). Ctrl-D to exit.")
        while True:
            try:
                line = input('> ')
            except EOFError:
                print()
                break
            try:
                self.execute_line(line)
            except NineVMError as e:
                print('Error:', e)

    def run_file(self, path):
        with open(path, 'r') as f:
            for i, raw in enumerate(f, 1):
                line = raw.rstrip('\n')
                if not line.strip():
                    continue
                try:
                    self.execute_line(line)
                except NineVMError as e:
                    print(f"Error on line {i}: {e}")


if __name__ == '__main__':
    vm = NineVM()
    if len(sys.argv) > 1:
        vm.run_file(sys.argv[1])
    else:
        vm.run_repl()
