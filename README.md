# Zangetsu Extensions

Personal anime extension repo for the Zangetsu app (Aniyomi-compatible).

Add this link in Zangetsu: Settings > Browse > Anime extension repos

```
https://raw.githubusercontent.com/tabib4085-spec/zangetsu-anime-repo/repo/index.min.json
```

Source code lives in
[tabib4085-spec/zangetsu-extensions](https://github.com/tabib4085-spec/zangetsu-extensions).
The workflow in this repo builds the extensions and publishes `apk/`, `icon/`,
`index.min.json` and `repo.json` to the `repo` branch.

Starter-pack extensions are trimmed from yuzono/anime-extensions with Apache
License 2.0 credits intact in the source repo. MovieBox is free content only;
premium content is never unlocked. AniLight is not published because its
playback is Turnstile-gated.

Signing: debug-signed until the owner adds `SIGNING_KEY`,
`KEY_STORE_PASSWORD`, `ALIAS` and `KEY_PASSWORD` secrets in this repo's
Settings > Secrets and variables > Actions.

Build note: retriggered 2026-12-17 after adding the missing `common/` files
(AndroidManifest.xml, proguard-rules.pro) to the source repo.

Last rebuild trigger: 2026-12-17 (ANV/MovieBox Spotless formatting fix).

Rebuild trigger: 2026-12-17 (ANV/MovieBox Spotless continuation indentation fix).

Rebuild trigger: 2026-12-17 (ANV native playback fix 16.2).

Rebuild trigger: 2026-12-17 (ANV Spotless import/template/blank-line fix).

Rebuild trigger: 2026-12-17 (ANV plain-text description 16.3).

Rebuild trigger: 2026-12-17 (ANV disguised HLS segment playback fix 16.4).

Rebuild trigger: 2026-12-17 (ANV 16.4 formatting + MovieBox search token fix 16.2).

Rebuild trigger: 2026-12-17 (ktlint spacing fix).

Rebuild trigger: 2026-12-17 (ANV 16.5).
