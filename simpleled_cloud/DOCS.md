# simpleLED Cloud

## Connect a server

1. Install the app, select **Start**, then **Open web UI**. Check startup settings and enable Watchdog for automatic recovery.
2. In the simpleLED Cloud dashboard, add a Home Assistant server or request a new code from the existing server card. Confirm installation.
3. With the owner’s permission, enter the code within 10 minutes and select **Connect and allow remote access**. The field clears automatically. Check the server name.
4. Approve access in the dashboard if you did not already request a link. Open the link to check that Home Assistant loads.

Select **Back to Home Assistant** to leave the app without disconnecting. Manage remote access in the web UI. The older configuration option is only used to migrate an existing setting.

## Check remote access

The app checks Home Assistant when you open the web UI with an active connection. The check is read-only. You do not need a helper app or a second administrator sign-in inside simpleLED Cloud.

- **Home Assistant accepts the connection** means the local check passed. Test the actual link in your dashboard. If it opens, you’re done.
- **Could not check access** means the result is unclear. Wait for Home Assistant to start and select **Check again**. Do not guess the address or change the port.
- **Add the app address in Home Assistant** means the local sign-in page responded but Home Assistant rejected a forwarded request (HTTP 400). Follow the steps below only if your link does not work.

The app checks internal HTTP ports 80 and 8123. Only one should serve the built-in Home Assistant sign-in provider. Other login providers or an internal HTTPS listener may prevent the check. It cannot change an existing route with an incorrect port.

## If Home Assistant rejects the proxy

Use an administrator account on Home Assistant OS with the HTTP server settings available in the UI. Before continuing, get the owner’s approval, make a backup and test another way to sign in, such as Nabu Casa. Keep it available.

1. Select **Copy and open settings**. If copying is blocked, copy the selected address manually and select **Open network settings**. You can also go to **Settings → System → Network → HTTP server**.
2. Enable **Trust X-Forwarded-For**. Add the copied address ending in `/32` as a separate entry under **Trusted proxies**. Keep the existing addresses, port and other settings. If the entry is already present or the settings are unavailable, stop and check the installation.
3. Saving these settings restarts Home Assistant. Test both the original connection and the dashboard link. Confirm in Home Assistant within five minutes only if both work. Otherwise allow Home Assistant to roll back.
4. Reopen this app to repeat the local check. If the local check passes but the link is missing, check the server card in your dashboard. Keep the current pairing.

If you left an older setup wizard before it confirmed session revocation, review the sessions under **Profile → Security** in Home Assistant and remove that wizard’s session.

## Update or change servers

Before updating, test your independent login and back up your installation. Update in place. Check the server name and access status. If necessary, select **Allow remote access** with the owner’s permission and approve the link in the dashboard. No app restart is required to change access.

To move to a different server card, disable access, wait for confirmation, unpair the old card and enter a new code after the next heartbeat. Never copy app data between servers.
