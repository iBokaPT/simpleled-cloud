# simpleLED Cloud

## Connect a server

1. Install the app, select **Start**, then **Open web UI**. Check startup settings and enable Watchdog for automatic recovery.
2. In the simpleLED Cloud dashboard, add a Home Assistant server or request a new code from the existing server card. Confirm installation.
3. With the owner’s permission, enter the code within 10 minutes and select **Connect and allow remote access**. The field clears automatically. Check the server name.
4. Approve access in the dashboard if you did not already request a link. Open the link to check that Home Assistant loads.

Select **Back to Home Assistant** to leave the app without disconnecting. Manage remote access in the web UI. The older configuration option is only used to migrate an existing setting.

## If the link returns HTTP 400

With remote access allowed, the app checks the local Home Assistant sign-in service on HTTP ports 80 and 8123. Exactly one must respond with the built-in Home Assistant login provider. If detection fails, the app retries automatically. An existing route with an incorrect port needs separate correction.

The setup wizard is experimental. It supports Home Assistant OS with Core 2026.12.x and plain HTTP on internal port 80 or 8123. Open the app through HTTPS, for example via Nabu Casa. Select **Set up access** in the app. The wizard uses the same window. Do not copy the wizard URL to another browser. Keep a working backup and an independent way to sign in. Avoid concurrent network changes.

1. Select **Check only** to inspect the settings. Sign in as an administrator. This check does not change settings or restart Home Assistant. Wait for the session revocation result.
2. If the link works, stop here. Otherwise, within 10 minutes of the error, open **Fix error 400**. Check the address and restart conditions. Only with the owner’s permission, select **Allow setup and restart** and sign in.
3. The wizard checks for a recent matching error and adds only the app address to the trusted proxies. It preserves existing entries and enables client IP forwarding. Both connections will briefly go offline.
4. After the restart, test both connections. Confirm the changes in Home Assistant within five minutes only if both work. Otherwise wait for rollback. If disconnected, check the result before retrying.

The browser temporarily has the signed-in administrator’s permissions. Wait until it requests session revocation. If you leave the wizard early or revocation is unconfirmed, remove the simpleled-cloud session in your Home Assistant profile under Security. The app does not receive permanent administrator rights.

## Update or change servers

Before updating, test your independent login and back up your installation. Update in place. Check the server name and access status. If necessary, select **Allow remote access** with the owner’s permission and approve the link in the dashboard. No app restart is required to change access.

To move to a different server card, disable access, wait for confirmation, unpair the old card and enter a new code after the next heartbeat. Never copy app data between servers.
