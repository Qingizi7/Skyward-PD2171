#!/usr/bin/env python3
"""Take the stock recovery image out of a phone's full update package.

The package is read over HTTP range requests: only the zip's central
directory and the recovery entry's compressed bytes are downloaded. The
entry is inflated and checked against the SHA-256 the device configuration
names, so an interrupted or replaced package is refused.

vivo's full packages keep the partition at firmware-update/recovery.img and
name the zip by an opaque id rather than the build, which is why the
configuration carries the image's own sum.

usage: tools/fetch_stock.py [--config devices/pd2171.toml] [--out stock/recovery.img]
"""
import argparse
import hashlib
import struct
import sys
import urllib.request
import zlib

UA = {"User-Agent": "skyward-fetch-stock/1.0"}


def read_toml(path):
    """The few keys this script needs, without a TOML dependency."""
    section = None
    values = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1].strip()
            elif "=" in line and section:
                key, value = line.split("=", 1)
                values[f"{section}.{key.strip()}"] = value.strip().strip('"')
    return values


def fetch(url, start, end):
    req = urllib.request.Request(url, headers={**UA, "Range": f"bytes={start}-{end}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def package_size(url):
    req = urllib.request.Request(url, headers=UA, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Length"])


def entries(url, size):
    """The zip's central directory, with each entry's local header offset."""
    tail = fetch(url, max(0, size - 65536), size - 1)
    eocd = tail.rfind(b"PK\x05\x06")
    if eocd < 0:
        sys.exit("the package has no zip end record")
    _, _, _, _, count, cd_size, cd_off, _ = struct.unpack_from("<IHHHHIIH", tail, eocd)
    if cd_off == 0xFFFFFFFF or cd_size == 0xFFFFFFFF or count == 0xFFFF:
        loc = tail.rfind(b"PK\x06\x07")
        if loc < 0:
            sys.exit("the package's zip64 end record is missing")
        _, _, z64_off, _ = struct.unpack_from("<IIQI", tail, loc)
        (_, _, _, _, _, _, _, count, cd_size, cd_off) = struct.unpack_from("<IQHHIIQQQQ", fetch(url, z64_off, z64_off + 55), 0)
    cd = fetch(url, cd_off, cd_off + cd_size - 1)
    pos = 0
    out = []
    for _ in range(count):
        (sig, _, _, _, method, _, _, _, csize, usize, nlen, elen, clen) = struct.unpack_from("<IHHHHHHIIIHHH", cd, pos)
        if sig != 0x02014B50:
            sys.exit("the package's central directory is damaged")
        name = cd[pos + 46 : pos + 46 + nlen].decode("utf-8", "replace")
        extra = cd[pos + 46 + nlen : pos + 46 + nlen + elen]
        off = struct.unpack_from("<I", cd, pos + 42)[0]
        if 0xFFFFFFFF in (csize, usize, off):
            i = 0
            while i + 4 <= len(extra):
                hid, hlen = struct.unpack_from("<HH", extra, i)
                if hid == 0x0001:
                    vals = list(struct.unpack_from("<" + "Q" * (hlen // 8), extra, i + 4))
                    if usize == 0xFFFFFFFF:
                        usize = vals.pop(0)
                    if csize == 0xFFFFFFFF:
                        csize = vals.pop(0)
                    if off == 0xFFFFFFFF:
                        off = vals.pop(0)
                    break
                i += 4 + hlen
        out.append({"name": name, "method": method, "csize": csize, "usize": usize, "off": off})
        pos += 46 + nlen + elen + clen
    return out


def data_offset(url, entry):
    head = fetch(url, entry["off"], entry["off"] + 29)
    sig, _, _, _, _, _, _, _, _, nlen, elen = struct.unpack("<IHHHHHIIIHH", head)
    if sig != 0x04034B50:
        sys.exit(f"{entry['name']}'s local header is damaged")
    return entry["off"] + 30 + nlen + elen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="devices/pd2171.toml")
    parser.add_argument("--out", default="stock/recovery.img")
    args = parser.parse_args()

    cfg = read_toml(args.config)
    try:
        package = cfg["stock.package"]
        digest = cfg["stock.recovery"]
        version = cfg["stock.version"]
    except KeyError as e:
        sys.exit(f"{args.config} names no {e.args[0].split('.')[0]} build (see [stock])")

    size = package_size(package)
    found = entries(package, size)
    wanted = [e for e in found if e["name"] in ("firmware-update/recovery.img", "recovery.img")]
    if not wanted:
        sys.exit(f"{package} holds no recovery image")
    entry = wanted[0]
    print(f"{version}: {entry['name']} is {entry['usize']} bytes in a {size}-byte package")

    start = data_offset(package, entry)
    print(f"downloading {entry['csize']} bytes at {start}")
    raw = zlib.decompress(fetch(package, start, start + entry["csize"] - 1), -15) if entry["method"] == 8 else fetch(package, start, start + entry["csize"] - 1)
    if len(raw) != entry["usize"]:
        sys.exit(f"the image came out {len(raw)} bytes, not {entry['usize']}")
    got = hashlib.sha256(raw).hexdigest()
    if got != digest:
        sys.exit(f"the image's SHA-256 is {got}, not the configuration's {digest}")

    import os

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "wb") as f:
        f.write(raw)
    print(f"wrote {args.out} ({len(raw)} bytes), its SHA-256 the one the configuration names")


if __name__ == "__main__":
    main()
