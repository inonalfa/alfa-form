# Changelog

## 1.0.0-rc3-web-preview (2026-12-19)

- First standalone open-source Web Preview repository and deterministic ZIP package (`ALFA FORM Display` + `ALFA FORM Text`, variable WOFF2 `wght` 300–900).
- Preserves exact RC3 web font binaries built from source commit `38cf6f60a2c3ffdaf0034c5d694bc42804ab825c` (Hebrew + Latin RC3 repairs).
- Ships both `site` (`core + ext`, ~123 KB core pair) and `full` (single file per face, ~163 KB pair) web profiles, plus optional `fallback-metrics.css`, `OFL.txt`, `NOTICE.md`, and `SHA256SUMS`.
- Explicitly excludes uncertified Full 1.0 OTF/TTF desktop binaries, `Text Italic`, and unreviewed Greek/Cyrillic/Arabic scripts.
