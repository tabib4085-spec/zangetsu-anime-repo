#!/usr/bin/env python3
"""Publish built extension APKs + legacy index.min.json into the repo branch checkout.

Usage: publish.py <source-checkout> <repo-branch-checkout>
Starter pack entries are mandatory; custom entries are included only if built.
"""
import hashlib, json, re, shutil, struct, sys
from pathlib import Path


def signing_fingerprint(apk_path):
    """SHA-256 (lowercase hex) of the first signer cert in the APK Signing Block."""
    data = Path(apk_path).read_bytes()
    eocd = data.rfind(b"PK\x05\x06")
    cd_off = struct.unpack_from("<I", data, eocd + 16)[0]
    if data[cd_off - 16:cd_off] != b"APK Sig Block 42":
        return None
    size = struct.unpack_from("<Q", data, cd_off - 24)[0]
    pos, end = cd_off - (size + 8) + 8, cd_off - 24

    def lp(buf, off):
        ln = struct.unpack_from("<I", buf, off)[0]
        return buf[off + 4:off + 4 + ln], off + 4 + ln

    while pos < end:
        ln = struct.unpack_from("<Q", data, pos)[0]
        block_id = struct.unpack_from("<I", data, pos + 8)[0]
        if block_id in (0x7109871A, 0xF05368C0, 0x1B93AD61):  # v2 / v3 / v3.1
            signer, _ = lp(data[pos + 12:pos + 8 + ln], 0)
            signed, _ = lp(signer, 0)
            _, off = lp(signed, 0)  # digests
            certs, _ = lp(signed, off)
            cert, _ = lp(certs, 0)
            return hashlib.sha256(cert).hexdigest()
        pos += 8 + ln
    return None

src, out = Path(sys.argv[1]), Path(sys.argv[2])
STARTER = {"anikoto", "animepahe", "anizone", "animeonsen", "kotokai"}
LANG = re.compile(r"aniyomi-([^.]+)")

apk_dir, icon_dir = out / "apk", out / "icon"
for d in (apk_dir, icon_dir):
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)

entries, seen = [], set()
for info_file in sorted(src.glob("src/**/build/keiyoushi-source-info.json")):
    info = json.loads(info_file.read_text(encoding="utf-8"))
    apks = list((info_file.parent / "outputs/apk").glob("*/*.apk"))
    if not apks:
        print("no apk for", info["packageName"])
        continue
    apk = apks[0]
    apk_name = apk.name.replace("-release.apk", ".apk").replace("-debug.apk", ".apk")
    shutil.copyfile(apk, apk_dir / apk_name)
    module = info["packageName"].rsplit(".", 1)[-1]
    seen.add(module)
    lang = LANG.search(apk_name).group(1)
    if len(info["sources"]) == 1:
        sl = info["sources"][0]["lang"]
        if sl not in ("all", "other") and lang not in ("all", "other"):
            lang = sl
    entries.append({
        "name": f"Aniyomi: {info['name']}",
        "pkg": info["packageName"],
        "apk": apk_name,
        "lang": lang,
        "code": info["versionCode"],
        "version": info["versionName"],
        "nsfw": 1 if info["contentWarning"] > 1 else 0,
        "torrent": 1 if info["isTorrent"] else 0,
        "sources": [{"name": s["name"], "lang": s["lang"], "id": str(s["id"]),
                     "baseUrl": s["baseUrl"]} for s in info["sources"]],
    })
    # Simple generated icon (no site artwork copied).
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (192, 192), (20, 20, 28))
        dr = ImageDraw.Draw(img)
        dr.ellipse([36, 36, 156, 156], outline=(245, 197, 24), width=10)
        dr.polygon([(82, 68), (82, 124), (128, 96)], fill=(255, 255, 255))
        img.save(icon_dir / f"{info['packageName']}.png")
    except Exception as e:
        print("icon skipped", info["packageName"], e)

missing = STARTER - seen
if missing:
    sys.exit(f"starter pack missing from build: {sorted(missing)}")
entries.sort(key=lambda e: e["pkg"])
(out / "index.min.json").write_text(
    json.dumps(entries, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
# Zangetsu/Aniyomi parses repo.json as {"meta": {...}} with a non-null
# signingKeyFingerprint (ExtensionRepoMetaDto); a flat shape fails with
# "Invalid repo URL". Fingerprint is read from a built APK's signing cert.
# NOTE: without signing secrets the CI debug key is ephemeral, so this
# fingerprint changes every run until the owner adds signing secrets.
fingerprint = signing_fingerprint(apk_dir / entries[0]["apk"])
if not fingerprint:
    sys.exit("could not read signing fingerprint from built APK")
(out / "repo.json").write_text(json.dumps({
    "meta": {
        "name": "Zangetsu Extensions",
        "shortName": "Zangetsu",
        "website": "https://github.com/tabib4085-spec/zangetsu-anime-repo",
        "signingKeyFingerprint": fingerprint,
    },
}, indent=2), encoding="utf-8")
print("published", [e["pkg"] + " v" + e["version"] for e in entries])
