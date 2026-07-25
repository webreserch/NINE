# minimal IPC helper for NINE (old-style Python compatibility)
# lib/nine_ipc.py
# Provides simple functions to GET slot values from the sandbox.
# Uses NINE_IPC_PORT and NINE_IPC_TOKEN environment variables (set by Sandbox.java)

import socket
import os

# read env
try:
    _PORT = int(os.environ.get('NINE_IPC_PORT', '0'))
    _TOKEN = os.environ.get('NINE_IPC_TOKEN', '')
except Exception:
    _PORT = 0
    _TOKEN = ''

HOST = '127.0.0.1'

def _query(cmd):
    if _PORT == 0 or not _TOKEN:
        raise RuntimeError('NINE IPC not configured (NINE_IPC_PORT/NINE_IPC_TOKEN)')
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((HOST, _PORT))
    # send token line first
    s.sendall((_TOKEN + '\n').encode('utf-8'))
    s.sendall((cmd + '\n').encode('utf-8'))
    # read a response line
    data = ''
    # read until newline
    while True:
        ch = s.recv(1)
        if not ch:
            break
        if ch == b'\n':
            break
        data += ch.decode('utf-8')
    s.close()
    return data

def get_slot(n):
    # n is integer 1..5
    if type(n) is not int:
        raise TypeError('slot must be int')
    if n < 1 or n > 5:
        raise ValueError('slot out of range')
    resp = _query('GET %02d' % n)
    if resp.startswith('OK '):
        return resp[3:]
    if resp.startswith('ADDR'):
        # older path: "ADDR XX value"
        parts = resp.split(' ', 3)
        if len(parts) >= 3:
            return parts[2] if len(parts) == 3 else parts[2] + ((' ' + parts[3]) if len(parts) > 3 else '')
    raise RuntimeError('unexpected response: ' + resp)

def get_all():
    # returns dict of slot->value
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((HOST, _PORT))
    s.sendall((_TOKEN + '\n').encode('utf-8'))
    s.sendall(('GETALL\n').encode('utf-8'))
    # read all lines until EOF
    buf = ''
    while True:
        chunk = s.recv(4096)
        if not chunk:
            break
        buf += chunk.decode('utf-8')
    s.close()
    lines = buf.split('\n')
    out = {}
    for L in lines:
        if not L: continue
        parts = L.split(' ', 3)
        if parts[0] == 'ADDR' and len(parts) >= 3:
            try:
                idx = int(parts[1])
            except:
                continue
            out[idx] = parts[2] if len(parts) == 3 else parts[2] + ((' ' + parts[3]) if len(parts) > 3 else '')
    return out
