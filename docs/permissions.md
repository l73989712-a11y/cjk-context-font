# Permissions

The v1.3.3 manifest requests only these permissions:

- `storage`: save synchronized preferences and local dictionaries/site rules.
- `contextMenus`: provide the optional right-click language and diagnostic actions.

The content script matches `http://*/*` and `https://*/*` and runs in every frame (`all_frames: true`), so embedded comment widgets and players are classified. Page-level queries from the popup are sent to `frameId: 0`. A frame asks the extension's top-frame script for the top host through the extension service worker; it remains inactive until that host is known. Disabling the top-level site disables its frames, and an independently disabled frame host stays disabled. No extra permission or network request is needed for this coordination.

No remote-code, telemetry, account, network-service, or extra host permission is used. Classification and configuration processing happen locally. The manifest does not request access to browser history, tabs, cookies, or downloads.
