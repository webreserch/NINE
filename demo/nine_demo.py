#! /usr/bin/env python
# demo/nine_demo.py
# Simple demo script that prints slots $01..$05 repeatedly.
import time
import nine_ipc

print 'Starting NINE demo (0.9.1 syntax)'
try:
    print 'slot $01 =', nine_ipc.get_slot(1)
    for i in range(2,6):
        print 'slot $%02d =' % i, nine_ipc.get_slot(i)
except Exception, e:
    print 'IPC error:', e

# loop to show changes from external writer
for i in range(10):
    try:
        vals = nine_ipc.get_all()
        for k in sorted(vals.keys()):
            print 'ADDR %02d =>' % k, vals[k]
    except Exception, e:
        print 'IPC error:', e
    time.sleep(2)
