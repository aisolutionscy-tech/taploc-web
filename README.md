# TapLoc free iPhone web beta

This version **does not require a paid Apple Developer account or a Mac**. It is an installable Home Screen **web app icon** (PWA), not a native iOS WidgetKit widget.

How it works:
1. Add the secure HTTPS site to the iPhone's Home Screen in Safari.
2. Tap its icon to open TapLoc and request a fresh GPS fix.
3. Tap **Choose who to send to** to invoke the native iOS sharing menu.
4. Choose a suggested recipient or app and confirm sending.

Due to iOS user-gesture requirements, a webpage cannot reliably start an asynchronous GPS request and open the Share Sheet from the **same tap**. This implementation deliberately makes sharing a second tap after GPS is ready. Suggested contacts depend on iOS and installed messaging apps.

### Publish for free

On Windows with Git and GitHub CLI already authenticated, download/clone the full private `taploc` repository and run `PUBLISH_FREE_IOS_WEB.cmd` from its root. The script creates a **separate public repo** `taploc-web`, uploads **only files from `web/`**, enables GitHub Pages, and prints the address:

`https://<github-user>.github.io/taploc-web/`

The private native app source remains private. The public web app has no backend, user account, analytics, trackers, ad SDKs or location history. GPS is read only when the user opens the single-purpose Home Screen app or presses the location button, stays in browser memory, and is shared only after they explicitly open the Share Sheet and select a recipient. It uses no cloud location service.

**Requirements:** HTTPS to use Geolocation and Web Share; Safari on iPhone. Use Settings to grant location when prompted. On desktop Safari, tap Find My Location manually.

**Not yet device verified.** Requires a real iPhone privacy, accuracy, permission and sharing smoke test.
