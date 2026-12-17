# 0.7.0

- Check the local connection automatically when you open the app. If Home Assistant rejects the proxy, copy the app’s address and open network settings in one step.
- The separate sign-in wizard has been removed. Only a Home Assistant administrator can save the network changes. Saving restarts Home Assistant.
- Before updating, test another way to sign in. Existing pairing and remote access choices are preserved.

# 0.6.6

- Set up access opens in the current Home Assistant window to keep the app session when using Companion.
- No new permissions. Home Assistant still requires administrator approval for network changes.
- Before updating, check that you have another way to sign in.

# 0.6.5

- Detect the local Home Assistant HTTP port (80 or 8123) for new and recreated connections. Retry if the result is unclear. Existing routes stay unchanged.
- The proxy setup wizard keeps either supported port. No extra permissions are required.
- Before updating, check that you have another way to sign in.

# 0.6.4

- Select **Back to Home Assistant** to leave the web UI without disconnecting remote access.
- The panel uses the Home Assistant page language when available. It defaults to English. The app description, documentation, release notes and setup wizard are now in English.
- Before updating, test an independent way to sign in. The app will briefly disconnect while it restarts.

# 0.6.3

- On first launch, the app imports the previous permission if Home Assistant supplies it. The choice saved in the web UI takes priority.
- If the setting is missing, remote access stays off without requesting tunnel deletion. Use an independent connection to restore access.
- Check your backup login before updating. If a tunnel was already removed, you may need to approve access again in the dashboard.

# 0.6.2

- Select **Connect and allow remote access** when entering the code. No separate configuration step or app restart is required.
- Manage access in the web UI. Check it after updating. If Home Assistant did not transfer your setting, access stays off until you allow it.

# 0.6.1

- Fixed the HTTP configuration check for Home Assistant 2026.12.2. The default disabled remote peer certificate check no longer blocks setup.
- **Check only** leaves settings unchanged and does not restart Home Assistant.

# 0.6.0

- **Check only** shows whether the app address is trusted without changing network settings or restarting Home Assistant.
- Open the browser wizard for error 400 from the main app. No separate helper is required.
- Review the address, restart conditions and rollback instructions before signing in. Confirmation after restart remains manual.

# 0.5.0

- Install the helper before starting the countdown. Update both apps before running the check.
- The helper checks the address and displays the result in its web UI. Changes require separate confirmation.

# 0.4.0

- Remote access setup stays available for ten minutes while connected.
- Added an experimental helper for error 400. Updating alone does not change trusted addresses or restart Home Assistant.
- Permissions and data are preserved. Check your backup login and create a backup before updating.

# 0.3.1

- Enlarged the icon and added a logo to the app card.
- Added help for error 400. Opening the connected app with remote access allowed logs the local app address.
- Kept the pairing and settings format from 0.3.0. No new permissions or changes to Home Assistant HTTP settings.

Back up your installation and check your backup login before updating. The connection pauses while the app restarts.

# 0.3.0

- Pair using a one-time code in the web UI.
