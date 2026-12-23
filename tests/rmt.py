#!/usr/bin/env python3
"""A stand-in for rsh and rmt: all machines are this one. rmt.py HOST [-l USER] COMMAND

RMT_DELAY is how many milliseconds everything takes to get here, and back. RMT_FULL is how many bytes
fit on the disk. The connection breaks off when RMT_BREAK bytes were read or written."""
import os, sys, threading, time
from queue import Queue

delay = float(os.environ.get("RMT_DELAY", 0)) / 1000
full = int(os.environ.get("RMT_FULL", 1 << 60))
broken = int(os.environ.get("RMT_BREAK", 1 << 60))
if os.environ.get("RMT_LOG"):
    with open(os.environ["RMT_LOG"], "a") as log:
        log.write(" ".join(sys.argv[1:]) + "\n")


def later(source, sink):
    """Pass on what `source` gives to `sink`, each bit after the delay."""
    q = Queue()

    def fill():
        while True:
            part = source()
            q.put((time.monotonic() + delay, part))
            if not part:
                return

    def drain():
        while True:
            at, part = q.get()
            time.sleep(max(0, at - time.monotonic()))
            if not part:
                return sink(None)
            sink(part)
    for run in fill, drain:
        threading.Thread(target=run, daemon=True).start()


if delay:
    # Whoever is at the other end doesn't get to see anything before it's there.
    r, w = os.pipe()
    later(lambda: os.read(0, 1 << 20), lambda part: os.write(w, part) if part else os.close(w))
    requests = os.fdopen(r, "rb")
    replies = Queue()
    done = threading.Event()

    def answer(part):
        try:
            os.write(1, part) if part else done.set()
        except BrokenPipeError:
            # Nobody is there to hear it any more. This has to end all threads.
            os._exit(0)
    later(replies.get, answer)
    say = replies.put
else:
    requests, done = os.fdopen(0, "rb"), None

    def say(b):
        try:
            os.write(1, b)
        except BrokenPipeError:
            sys.exit()
fd, moved = -1, 0
FLAGS = {name: getattr(os, name) for name in ("O_RDONLY", "O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC")}
while True:
    line = requests.readline()
    if not line:
        break
    what, rest = line[:1], line[1:-1]
    try:
        if what == b"O":
            flags = 0
            for word in requests.readline().split()[1].split(b"|"):
                flags |= FLAGS[word.decode()]
            if fd >= 0:
                os.close(fd)
            fd = os.open(rest, flags, 0o666)
            say(b"A0\n")
        elif what == b"C":
            os.close(fd)
            say(b"A0\n")
            break
        elif what == b"L":
            say(b"A%d\n" % os.lseek(fd, int(requests.readline()), int(rest)))
        elif what == b"I":
            requests.readline()
            raise OSError(25, "Not a tape")
        elif what == b"R":
            part = os.read(fd, int(rest))
            moved += len(part)
            if moved > broken:
                say(b"A%d\n%s" % (len(part), part[:len(part) // 2]))
                break
            say(b"A%d\n%s" % (len(part), part))
        elif what == b"W":
            part = requests.read(int(rest))
            moved += len(part)
            if moved > broken:
                break
            if moved > full:
                raise OSError(28, "No space left on device")
            say(b"A%d\n" % os.write(fd, part))
        else:
            say(b"E22\nGarbage command\n")
            break
    except OSError as e:
        say(b"E%d\n%s\n" % (e.errno, e.strerror.encode()))
say(b"")
if done:
    done.wait()
