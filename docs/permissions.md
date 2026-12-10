# Permissions

The v1.3.3 manifest requests only these permissions:

- `storage`: save synchronized preferences and local dictionaries/site rules.
- `contextMenus`: provide the optional right-click language and diagnostic actions.

The content script matches `http://*/*` and `https://*/*` and runs in every frame (`all_frames: true`), so embedded comment widgets and players are classified with the same rules as the top document. Frames only render fonts; page-level queries from the popup are sent to `frameId: 0`, and configuration changes reach subframes through `storage.onChanged`. Loading the same extension into child frames does not add any host permission or network access.

No remote-code, telemetry, account, network-service, or extra host permission is used. Classification and configuration processing happen locally. The manifest does not request access to browser history, tabs, cookies, or downloads.
