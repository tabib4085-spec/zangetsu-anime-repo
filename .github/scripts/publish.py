#!/usr/bin/env python3
"""Our own extension-repo publisher.

Reads built APKs plus a metadata JSON produced by discover.py / CI, then
emits the distribution branch contents:

    apk/<file>.apk  icon/<pkg>.png
    index.json  index.min.json  index.pb  repo.json  index.html

Design rules (ours, from studying how extension repos behave):
- Refuse to publish unsigned / fingerprint-less builds unless explicitly
  told this is a local fixture (--allow-unsigned). Debug-signed builds
  (Dost cannot install Termux yet, stable key later) are allowed only
  when explicitly flagged --debug, still require the real fingerprint
  of the debug cert, and are marked as debug in index.html/README.md.
  A changing debug fingerprint breaks updates, so silence is a bug.
- Every entry must have its APK present and an extractable launcher icon.
  The icon in icon/ is pulled from the APK itself, so what the store
  shows is exactly what installs.
- index.min.json (V1) is authoritative. index.pb (V2) is a protobuf
  encoding of the same entries; verify it against the app's parser
  before relying on it, V1 stays as the fallback link.
"""
import argparse
import hashlib
import html
import json
import shutil
import sys
import zipfile
from pathlib import Path

REQUIRED = ("name", "pkg", "apk", "lang", "code", "version")


def fail(msg):
    print(f"publish: error: {msg}", file=sys.stderr)
    sys.exit(1)


def extract_icon(apk_path: Path, dest: Path) -> None:
    """Pull the largest ic_launcher png out of an APK (a zip)."""
    with zipfile.ZipFile(apk_path) as zf:
        candidates = [
            info for info in zf.infolist()
            if info.filename.endswith(".png") and "ic_launcher" in info.filename
        ]
        if not candidates:
            fail(f"{apk_path.name}: no ic_launcher png inside APK")
        # Prefer the highest-density mipmap, then the biggest file.
        def rank(info):
            density = 0
            for i, tag in enumerate(
                ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi")
            ):
                if tag in info.filename:
                    density = i + 1
            return (density, info.file_size)

        best = max(candidates, key=rank)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(zf.read(best.filename))


# --- minimal protobuf wire encoding (our schema, see docs) -----------------
def varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def field_bytes(num: int, payload: bytes) -> bytes:
    return varint((num << 3) | 2) + varint(len(payload)) + payload


def field_str(num: int, s: str) -> bytes:
    return field_bytes(num, s.encode("utf-8"))


def field_varint(num: int, n: int) -> bytes:
    return varint((num << 3) | 0) + varint(int(n))


def encode_source(src: dict) -> bytes:
    out = field_str(1, src.get("name", ""))
    out += field_str(2, src.get("lang", ""))
    out += field_str(3, src.get("baseUrl", ""))
    return out


def encode_extension(e: dict) -> bytes:
    out = field_str(1, e["name"])
    out += field_str(2, e["pkg"])
    out += field_str(3, e["apk"])
    out += field_str(4, e["lang"])
    out += field_varint(5, e["code"])
    out += field_str(6, e["version"])
    out += field_varint(7, 1 if e.get("nsfw") else 0)
    out += field_varint(8, 1 if e.get("torrent") else 0)
    for src in e.get("sources", []):
        out += field_bytes(9, encode_source(src))
    return out


def encode_index(entries) -> bytes:
    return b"".join(field_bytes(1, encode_extension(e)) for e in entries)


# --- main -------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apks-dir", required=True)
    ap.add_argument("--metadata", required=True, help="JSON list of entries")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fingerprint", default="",
                    help="SHA-256 signing cert fingerprint, hex, no colons")
    ap.add_argument("--allow-unsigned", action="store_true",
                    help="local fixture only; never in CI")
    ap.add_argument("--debug", action="store_true",
                    help="explicitly debug-signed publish (test phase); "
                         "fingerprint of the debug cert still required")
    ap.add_argument("--repo-name", default="Zangetsu Extensions")
    ap.add_argument("--repo-short", default="Zangetsu")
    ap.add_argument("--website",
                    default="https://github.com/tabib4085-spec/zangetsu-anime-repo")
    ap.add_argument("--raw-base",
                    default="https://raw.githubusercontent.com/"
                            "tabib4085-spec/zangetsu-anime-repo/repo")
    args = ap.parse_args()

    fingerprint = args.fingerprint.replace(":", "").strip().lower()
    if args.debug and not fingerprint:
        fail("--debug still requires the debug cert fingerprint; "
             "refusing fingerprint-less publish")
    if not fingerprint and not args.allow_unsigned:
        fail("no signing fingerprint; refusing to publish unsigned build "
             "(pass --allow-unsigned only for local fixtures)")
    if fingerprint and (len(fingerprint) != 64 or
                        any(c not in "0123456789abcdef" for c in fingerprint)):
        fail("fingerprint must be 64 hex chars (SHA-256)")

    entries = json.loads(Path(args.metadata).read_text())
    if not isinstance(entries, list) or not entries:
        fail("metadata must be a non-empty JSON list")

    apks_dir, out = Path(args.apks_dir), Path(args.out)
    seen_pkg = set()
    for e in entries:
        for key in REQUIRED:
            if key not in e:
                fail(f"entry missing {key}: {e}")
        if e["pkg"] in seen_pkg:
            fail(f"duplicate pkg {e['pkg']}")
        seen_pkg.add(e["pkg"])
        e.setdefault("nsfw", False)
        e.setdefault("torrent", False)
        e.setdefault("sources", [])
        if not (apks_dir / e["apk"]).is_file():
            fail(f"APK not found: {e['apk']}")

    entries.sort(key=lambda e: (e["lang"], e["name"].lower()))

    if out.exists():
        shutil.rmtree(out)
    (out / "apk").mkdir(parents=True)
    (out / "icon").mkdir(parents=True)

    for e in entries:
        src_apk = apks_dir / e["apk"]
        shutil.copyfile(src_apk, out / "apk" / e["apk"])
        extract_icon(src_apk, out / "icon" / f"{e['pkg']}.png")

    (out / "index.json").write_text(
        json.dumps(entries, indent=2, ensure_ascii=False) + "\n")
    (out / "index.min.json").write_text(
        json.dumps(entries, separators=(",", ":"), ensure_ascii=False))
    (out / "index.pb").write_bytes(encode_index(entries))

    repo = {
        "index_v2": f"{args.raw_base}/index.pb",
        "index_v1": f"{args.raw_base}/index.min.json",
        "meta": {
            "name": args.repo_name,
            "shortName": args.repo_short,
            "website": args.website,
            "signingKeyFingerprint": fingerprint or None,
        },
    }
    (out / "repo.json").write_text(json.dumps(repo, indent=2) + "\n")

    rows = "\n".join(
        f'<li><img src="icon/{html.escape(e["pkg"])}.png" width="32" '
        f'alt=""> <a href="apk/{html.escape(e["apk"])}">'
        f'{html.escape(e["name"])}</a> {html.escape(e["version"])} '
        f'({html.escape(e["lang"])})</li>'
        for e in entries
    )
    mode = "debug" if args.debug else "stable"
    banner = (
        "<p><strong>Debug-signed test publish.</strong> Updates may "
        "require reinstall until the stable signing key is added.</p>\n"
        if args.debug else ""
    )
    (out / "index.html").write_text(
        "<!doctype html>\n<html><head><meta charset=\"utf-8\">"
        f"<title>{html.escape(args.repo_name)}</title></head><body>"
        f"<h1>{html.escape(args.repo_name)}</h1>\n{banner}<ul>\n{rows}\n</ul>"
        "</body></html>\n")
    (out / "README.md").write_text(
        f"# {args.repo_name}\n\n"
        f"Signing mode: **{mode}**"
        + (" (test publish; updates may require reinstall until the "
           "stable key is added)\n" if args.debug else "\n")
        + f"\nInstall link: {args.raw_base}/index.min.json\n")

    digest = hashlib.sha256((out / "index.min.json").read_bytes()).hexdigest()
    print(f"publish: {len(entries)} extensions -> {out} "
          f"[{mode}-signed] (index.min.json sha256 {digest[:12]})")


if __name__ == "__main__":
    main()
