# Permissions

The v1.2.0 manifest requests only these permissions:

- `storage`: save synchronized preferences and local dictionaries/site rules.
- `contextMenus`: provide the optional right-click language and diagnostic actions.

The content script matches `http://*/*` and `https://*/*`, so it can classify eligible text on ordinary HTTP and HTTPS pages. `all_frames` is `false`; the extension does not automatically inject into every iframe.

No remote-code, telemetry, account, network-service, or extra host permission is used. Classification and configuration processing happen locally. The manifest does not request access to browser history, tabs, cookies, or downloads.
