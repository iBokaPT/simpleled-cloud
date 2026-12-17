# simpleLED Cloud

Connect Home Assistant to your simpleLED Cloud dashboard with a one-time code. Check the connection and manage remote access from the app.

## Get started

1. Install the app, select **Start**, then **Open web UI**.
2. In your simpleLED Cloud dashboard, add a server or request a new code for the existing server.
3. With the owner’s permission, enter the code and select **Connect and allow remote access**. Check the server name.
4. If you did not request a link when adding the server, approve access in the dashboard.

**Back to Home Assistant** leaves the app running. **Disable remote access** disconnects the remote link.

Open the dashboard link. If it works, you’re done. If Home Assistant rejects the connection (400), the app shows the address to add and a **Copy and open settings** button. Check **Documentation** before saving network settings. Saving restarts Home Assistant. Keep an independent way to sign in.

## Before updating

Check that you can sign in without the simpleLED Cloud link. Back up your installation and update in place. After the update, check the server name and remote access status. If access is off, use your independent connection to open the web UI and select **Allow remote access** with the owner’s permission. Check the dashboard for any pending approval. Keep the existing pairing.
