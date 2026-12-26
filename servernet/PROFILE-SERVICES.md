# ServerNet profile services

Studio links the signed-in customer’s panel inventory at login. In Connections, use **My ServerNet services** to search or filter, inspect a service, attach it to a chat or open its console page. In the composer, **Services** opens the same list. No hosting password or panel API key is needed. A session issued before this feature needs one new sign-in.

## Using the feature

- Ask “What is the status of my VPS?” or «دامنه‌های من کی منقضی می‌شوند؟». A visible chip identifies a suggested service or category before sending. Remove the chip to send without that context. Suggestions apply to a single turn. A manual selection stays visible for follow-ups until you detach it or switch chats.
- For a server, open **Manage**. Only actions available for that active instance are shown. Review the exact service number, effect on availability and billing notice, then confirm. An accepted request is not a verified power state. Check the latest observation in the panel. If the outcome is uncertain, check the panel before another request.
- For eligible ServerNet cPanel hosting choose **Edit site files**, enter an existing HTML or CSS path relative to public_html and review the proposed differences. The existing website workflow provides confirmation, stale-version checks and undo. Unsupported panels and CMS content can still use the separate [website connections](SITE-CONNECTIONS.md).
- Domain cards include expiry, renewal, lock state and nameservers where available. Managed DNS cards report counts by record type. Use the linked panel for record or registrar changes, orders, cancellation, credentials, consoles and advanced settings.

## Data flow and limits

The app requests its own inventory at sign-in and refreshes it periodically while visible. The catalog is held in React state. Only selected chat requests include a resource key. The server loads a fresh card before every use, for both Free Chat and paid chat models. A group sends a bounded sample with the exact total. No panel information is appended to unrelated chat by default. Normal conversation history can retain the user's prompt and the model's answer.

The authenticated hosted server and first-party panel validate a dedicated grant and signed, expiring requests bound to the session identity. Older sessions keep their original capabilities. Resource names and model output are data. The model cannot issue API requests or approve actions. Browser mutation endpoints require the session, exact origin and CSRF header. Power confirmations expire in two minutes, are consumed before dispatch and are tied to the session, account, action and service revision. The panel applies normal ownership, power, idempotency and billing checks. There are no general command, file download or raw provider tools.

Managed cPanel work requires an active provisioned account, verified TLS, a matched hosting identity and an existing regular UTF-8 file up to 256 KiB. No executable files, dotfiles or symlinks are supported. Only editable fields go to the model. Review data is encrypted and tied to the current session. A change to the account, ownership or content invalidates an old proposal. Other file managers can still modify a file outside Studio, so avoid simultaneous edits.

## Verification

Run the hosted pytest suite and the web tests and production build. Run `servernet/tools/check_site_ui.py` against the build with Chromium. The fixtures simulate account changes, scoped inventory, model switching, duplicate and expired approvals, website review and recovery. No provider, real customer operation or paid model call is required.
