DisasterBot v0.2 – Windows
Extract all files, run BUILD.bat, then open dist\DisasterBot.exe.
Existing settings in %APPDATA%\DisasterBot are preserved.

One-time setup: register an application at https://dev.twitch.tv/console/apps
Choose a public client (device authorization flow). Twitch may require an OAuth redirect URL to register; use http://localhost if required. No client secret is used. Copy the Client ID into Connection. Enter your channel, click Login with Twitch, and enter the displayed code on Twitch's browser page. The bot detects the authorized username automatically. Use saved Twitch login next time. Tokens are stored through keyring (Windows Credential Manager on Windows). Expired or near-expiry saved tokens are refreshed when reconnecting, if Twitch issued a refresh token. Continuous in-session renewal is not implemented. Forget saved login removes local credentials; revoke access on Twitch separately if desired.
Manual token login remains available and validates the token before connecting. Required scopes: chat:read and chat:edit. Never share tokens.
Windows build and live Twitch authentication require testing on your PC.

Version 0.2.1: IRC login waits for 001, recognizes JOIN/ROOMSTATE/366, and times out after 20 seconds. See Dashboard for connection diagnostics.

Version 0.2.1: IRC login and channel join diagnostics, bounded handshake, nonblocking browser authorization. Check Dashboard for authorization code and connection stages.
