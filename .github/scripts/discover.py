#!/usr/bin/env python3
"""Discover our extension modules in the source checkout.

Retrigger note 2026-12-17: source modules fixed (icon densities,
spotless gate off); this comment push reruns the publish workflow.

A module is src/<lang>/<name>/build.gradle.kts with a yuzono { } block
(the platform DSL our source repo already uses). We parse only the
fields the index needs: name, versionCode, libVersion, lang, baseUrl,
contentWarning. Output: JSON list on stdout, one object per module,
including the Gradle task path and the APK file name CI should expect.

Usage: discover.py <source-root>
"""
import json
import re
import sys
from pathlib import Path


def grab(pattern, text, default=None):
    m = re.search(pattern, text)
    return m.group(1) if m else default


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    modules = []
    allow = None
    allow_file = root / "modules.txt"
    if allow_file.exists():
        allow = {line.strip() for line in allow_file.read_text().splitlines()
                 if line.strip() and not line.strip().startswith("#")}
    for gradle in sorted(root.glob("src/*/*/build.gradle.kts")):
        text = gradle.read_text()
        lang_dir, name_dir = gradle.parent.parent.name, gradle.parent.name
        if allow is not None and f"{lang_dir}/{name_dir}" not in allow:
            continue
        name = grab(r'name\s*=\s*"([^"]+)"', text, name_dir)
        version_code = int(grab(r"versionCode\s*=\s*(\d+)", text, "1"))
        lib = grab(r'libVersion\s*=\s*"([^"]+)"', text, "16")
        lang = grab(r'lang\s*=\s*"([^"]+)"', text, lang_dir)
        base_url = grab(r'baseUrl\s*=\s*"([^"]+)"', text, "")
        warning = grab(r"contentWarning\s*=\s*ContentWarning\.(\w+)", text, "")
        pkg = f"eu.kanade.tachiyomi.animeextension.{lang}.{name_dir}"
        modules.append({
            "name": f"Aniyomi: {name}",
            "displayName": name,
            "pkg": pkg,
            "lang": lang,
            "code": version_code,
            "version": f"{lib}.{version_code}",
            "nsfw": warning in ("NSFW", "MIXED"),
            "torrent": False,
            "apk": f"aniyomi-{lang}.{name_dir}-v{lib}.{version_code}.apk",
            "task": f":src:{lang_dir}:{name_dir}:assembleRelease",
            "moduleDir": str(gradle.parent.relative_to(root)),
            "sources": [{"name": name, "lang": lang, "baseUrl": base_url}],
        })
    if not modules:
        print("discover: no modules found", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(modules, indent=2))


if __name__ == "__main__":
    main()

# retrigger: gradlew bootstrap fix in source repo

# retrigger: ANV AnimiruOnly opt-in fix
