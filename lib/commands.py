# Module 'commands'
#
# Various tools for executing commands and looking at their output and status.

import rand
import os
import stat
import path
import subprocess
import tempfile


# Get 'ls -l' status for an object into a string
#
def getstatus(file):
	return getoutput('ls -ld' + mkarg(file))


# Get the output from a shell command into a string.
# The exit status is ignored; a trailing newline is stripped.
#
def getoutput(cmd):
	return getstatusoutput(cmd)[1]


# Ditto but preserving the exit status.
# Returns a pair (sts, output)
#
def getstatusoutput(cmd):
	# Use a secure temporary file and subprocess to capture output.
	tmp = None
	try:
		with tempfile.NamedTemporaryFile(delete=False) as tf:
			tmp = tf.name
		# Use the shell because callers build the command string; keep behavior
		# but capture stdout/stderr into the temp file.
		sts = subprocess.call(cmd + ' >' + tmp + ' 2>&1', shell=True)
		text = readfile(tmp)
	finally:
		if tmp is not None:
			try:
				os.remove(tmp)
			except Exception:
				pass
	if text.endswith('\n'):
		text = text[:-1]
	return sts, text


# Return a string containing a file's contents.
#
def readfile(fn):
	try:
		st = os.stat(fn)
	size = st[stat.ST_SIZE]
	except Exception:
		raise
	if not size:
		return ''
	fp = open(fn, 'r')
	try:
		return fp.read()
	finally:
		fp.close()


# Make command argument from directory and pathname (prefix space, add quotes).
#
def mk2arg(head, x):
	return mkarg(path.cat(head, x))


# Make a shell command argument from a string.
# Two strategies: enclose in single quotes if it contains none;
# otherwis, enclose in double quotes and prefix quotable characters
# with backslash.
#
def mkarg(x):
	if "'" not in x:
		return ' \'' + x + '\''
	s = ' "'
	for c in x:
		if c in '\\\$"':
			s = s + '\\'
		s = s + c
	s = s + '"'
	return s
