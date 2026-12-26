# IT Security, Passwords & VPN Policy

**Document ID:** IT-POL-002
**Effective Date:** January 1, 2026
**Owner:** Information Security & IT

## Password & SSO Requirements
- Single Sign-On (SSO) via Okta is mandatory for all company SaaS applications.
- Passwords must be at least 14 characters long and stored in the company-approved password manager (1Password).
- Multi-Factor Authentication (MFA) using a hardware security key or authenticator app (not SMS) is mandatory for all accounts.
- Never share passwords, MFA codes, or API keys over Slack, email, or chat tools.

## VPN Usage & Troubleshooting
- The company WireGuard VPN is required whenever accessing internal staging servers, admin portals, or connecting from public Wi-Fi networks (cafes, airports, hotels).
- If the VPN disconnects repeatedly:
  1. Update the WireGuard client to the latest version from the IT Self-Service Portal.
  2. Switch DNS from ISP default to automatic or `1.1.1.1` / `8.8.8.8` and disable IPv6 temporarily on home routers that drop keep-alive packets.
  3. Toggle "Persistent Keepalive = 25" in your WireGuard profile settings.
  4. If disconnects persist after these steps, open a Medium-priority IT ticket with your OS version and approximate disconnect interval.

## Lost or Stolen Devices
- Report lost or stolen laptops or company phones **immediately** (within 1 hour) by opening a Critical-priority IT ticket or calling the IT Security hotline.
- IT will remotely lock the device, revoke SSO sessions, and rotate active VPN certificates.

## Phishing & Suspicious Activity
- Never click links or enter credentials in unexpected login prompts.
- Forward suspected phishing emails as attachments to IT Security and create an IT ticket if you already clicked a link or entered credentials.

## Patching & Disk Encryption
- Full-disk encryption (FileVault on macOS, BitLocker on Windows) must stay enabled at all times.
- Operating system security updates must be installed within 7 days of release (within 48 hours for critical zero-day patches).
