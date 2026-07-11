#!/usr/bin/env python3
"""
Prototype NINE VM interpreter
- Supports commands: NINE; WRITE(...); REPLACE(...); TERMINATE(...); DUMP(...)
- Tag support: ::sandbox and ::everything (tags appear right before semicolon)
- Address syntax: $HEX (e.g. $0A), inside parentheses addresses are typically written as [$0A]
- Every command must end with a semicolon ';'

Usage:
  python3 nine_vm.py            # enters a simple REPL
  python3 nine_vm.py commands.txt  # run commands from a file

This is a small prototype to exercise the command grammar and semantics.
"""
import re
import sys
from copy import deepcopy

MEMORY_SIZE = 0x100  # 256 bytes
NINE_BYTE = 0x09     # starter byte at $00

class NineVMError(Exception):
    pass

class MemoryInstance:
    def __init__(self, size=MEMORY_SIZE):
        self.size = size
        self.mem = bytearray([0x00]*size)

    def read(self, addr):
        if not (0 <= addr < self.size):
            raise NineVMError(f"address out of range: {hex(addr)}")
        return self.mem[addr]

    def write(self, addr, val):
        if not (0 <= addr < self.size):
            raise NineVMError(f"address out of range: {hex(addr)}")
        self.mem[addr] = val & 0xFF

    def dump(self, start=0, length=16):
        end = min(self.size, start+length)
        lines = []
        for i in range(start, end, 16):
            chunk = self.mem[i:i+16]
            hexs = ' '.join(f"{b:02X}" for b in chunk)
            lines.append(f"${i:02X}: {hexs}")
        return '\n'.join(lines)

class NineVM:
    def __init__(self):
        # main instance and optional sandbox instances
        self.main = MemoryInstance()
        self.sandboxes = {}  # name -> MemoryInstance (unnamed single sandbox supported with key 'default')
        # initialize NINE starter byte at $00
        self.main.write(0x00, NINE_BYTE)

    def get_instance(self, tags):
        # returns (instance, instance_name, is_sandbox_flag)
        if '::sandbox' in tags:
            name = 'default'
            if name not in self.sandboxes:
                self.sandboxes[name] = deepcopy(self.main)  # sandbox starts as a copy of main
            return self.sandboxes[name], name, True
        return self.main, 'main', False

    def parse_address(self, token):
        # token may be like $1A or [$1A]
        token = token.strip()
        token = token.strip('[]')
        if not token.startswith('$'):
            raise NineVMError(f"invalid address literal: {token}")
        try:
            return int(token[1:], 16)
        except ValueError:
            raise NineVMError(f"invalid hex address: {token}")

    def parse_byte(self, token):
        token = token.strip()
        if not token.startswith('$'):
            raise NineVMError(f"invalid byte literal: {token}")
        try:
            return int(token[1:], 16) & 0xFF
        except ValueError:
            raise NineVMError(f"invalid hex byte: {token}")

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
            # NINE; sets $00 to NINE_BYTE
            inst, name, is_sandbox = self.get_instance(tags)
            inst.write(0x00, NINE_BYTE)
            print(f"[{name}] set $00 = NINE({NINE_BYTE:#04x})")
            return
        if cmd == 'WRITE':
            # WRITE([$addr], $BB)
            args_inner = args.strip('()')
            parts = [p.strip() for p in args_inner.split(',') if p.strip()]
            if len(parts) != 2:
                raise NineVMError('WRITE requires two arguments: address, byte')
            addr = self.parse_address(parts[0])
            val = self.parse_byte(parts[1])
            inst, name, is_sandbox = self.get_instance(tags)
            # interpreter rule: interpreter can write to sandbox only (here we allow writes to sandbox/main as requested)
            inst.write(addr, val)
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
            addr = self.parse_address(addr_tok)
            bytes_tokens = [t for t in seq_tok.split() if t.strip()]
            seq = [self.parse_byte(t) for t in bytes_tokens]
            inst, name, is_sandbox = self.get_instance(tags)
            for i, b in enumerate(seq):
                inst.write(addr + i, b)
            print(f"[{name}] REPLACE at {addr_tok} with {len(seq)} byte(s)")
            return
        if cmd == 'TERMINATE':
            # TERMINATE([$addr]) -> write $00
            args_inner = args.strip('()')
            addr = self.parse_address(args_inner)
            inst, name, is_sandbox = self.get_instance(tags)
            inst.write(addr, 0x00)
            print(f"[{name}] TERMINATE {args_inner} -> $00")
            return
        if cmd == 'DUMP':
            # DUMP([$start], $len) or DUMP([$start], N)
            args_inner = args.strip('()')
            parts = [p.strip() for p in args_inner.split(',') if p.strip()]
            if len(parts) != 2:
                raise NineVMError('DUMP requires two arguments: start, length')
            start = self.parse_address(parts[0])
            # length may be decimal number or $HEX
            length_tok = parts[1]
            if length_tok.startswith('$'):
                length = int(length_tok[1:], 16)
            else:
                length = int(length_tok)
            inst, name, is_sandbox = self.get_instance(tags)
            print(f"[{name}] DUMP from {parts[0]} len {length}")
            print(inst.dump(start, length))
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
