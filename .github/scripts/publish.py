#!/usr/bin/env python3
"""Publish built extension APKs + legacy index.min.json into the repo branch checkout.

Usage: publish.py <source-checkout> <repo-branch-checkout>
Starter pack entries are mandatory; custom entries are included only if built.
"""
import json, re, shutil, sys
from pathlib import Path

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
(out / "repo.json").write_text(json.dumps({
    "name": "Zangetsu Extensions",
    "website": "https://github.com/tabib4085-spec/zangetsu-anime-repo",
    "signingKeyFingerprint": None,
}, indent=2), encoding="utf-8")
print("published", [e["pkg"] + " v" + e["version"] for e in entries])
