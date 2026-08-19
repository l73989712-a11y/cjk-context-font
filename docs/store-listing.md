# Store listing draft

## Short description

Choose CJK fonts from local language context without uploading page text.

## Main features

Classifies local text as Simplified Chinese, Traditional Chinese, Japanese, or Korean; supports personal dictionaries, site rules, stable DOM defaults, dynamic pages, diagnostics, and configuration backup.

## Data use and privacy

All classification and configuration processing is local. The extension has no telemetry, advertising, remote code, account system, or server-side browsing data collection. See [PRIVACY.md](../PRIVACY.md).

## Permission rationale

`storage` saves settings and dictionaries. `contextMenus` provides optional right-click actions. HTTP/HTTPS content scripts apply the local font selection on eligible pages; `all_frames` remains disabled.

## Known limitations

Short strings containing only shared Han characters can be genuinely ambiguous. Users can resolve these cases with a personal dictionary, a site rule, or a manual mark. Pages may also block style overrides.

## Support link

Replace this placeholder with the repository or store support URL after publication. Do not claim that the extension is listed, approved, or downloaded until that is true.
