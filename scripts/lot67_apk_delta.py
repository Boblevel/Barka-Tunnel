"""Transfer only missing APK bytes. Never modify the live release."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

LIMIT = 128 * 1024 * 1024
APK = "BarkaTunnel-release.apk"
LIVE = Path("/opt/Barka-Tunnel/backend/data/releases/BarkaTunnel.apk")


def blocks(stream):
    # A two-byte boundary lets identical regions match even after a size change.
    data = b""
    offset = 0
    while True:
        data += stream.read(262144 - len(data))
        if not data:
            break
        at = data.find(b"\x47\x53", 8192)
        end = at + 2 if at >= 0 else len(data)
        block, data = data[:end], data[end:]
        yield offset, block, hashlib.sha256(block).hexdigest()
        offset += end


def basis():
    f = os.fdopen(os.open(LIVE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb")
    info = os.fstat(f.fileno())
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= LIMIT:
        f.close()
        raise ValueError("Base APK incorrecte.")
    return f


def prepare(folder):
    try:
        index = json.loads((folder / "index.json").read_text())
        if not isinstance(index, dict):
            index = {}
    except ValueError:
        index = {}
    plan = []
    reused = 0
    with open(APK, "rb") as src, (folder / "apk.bytes").open("wb") as out:
        for _, block, key in blocks(src):
            pos = index.get(key)
            if type(pos) is int and 0 <= pos <= LIMIT - len(block):
                reused += len(block)
            else:
                pos = -1
                out.write(block)
            plan.append((pos, len(block)))
    (folder / "apk.plan").write_text(json.dumps(plan))
    print(f"APK : {reused} octets réutilisables, {(folder / 'apk.bytes').stat().st_size} octets à transmettre.")


def restore():
    from contextlib import ExitStack
    with ExitStack() as stack:
        old = None
        delta = stack.enter_context(open("apk.bytes", "rb"))
        dest = stack.enter_context(open(APK, "wb"))
        for pos, size in json.loads(Path("apk.plan").read_text()):
            if not (0 < size <= 262144 and dest.tell() + size <= LIMIT):
                raise ValueError("Taille de bloc incorrecte.")
            src = delta
            if pos != -1:
                if old is None:
                    old = stack.enter_context(basis())
                old.seek(pos)
                src = old
            block = src.read(size)
            if len(block) != size:
                raise ValueError("Bloc APK incomplet.")
            dest.write(block)
        if delta.read(1) or not dest.tell():
            raise ValueError("Fin du transfert incorrecte.")
    # The caller verifies SHA256SUMS against the original signed APK before install.


if __name__ == "__main__":
    if sys.argv[1] == "index":
        with basis() as f:
            print(json.dumps({key: pos for pos, _, key in blocks(f)}, separators=(",", ":")))
    elif sys.argv[1] == "prepare":
        prepare(Path(sys.argv[2]))
    elif sys.argv[1] == "restore":
        restore()
    else:
        sys.exit("Mode inconnu.")
