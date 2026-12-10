# Asset Sources

This project currently uses custom vector brand marks and neutral CSS UI surfaces rather than downloaded stock photography.

## Brand and Icon Assets

| Local file | Asset Type | License / Origin | Usage |
|---|---|---|---|
| `frontend/app/icon.svg` | Minimal SVG ticket/reply mark | Created in-repository for Support Ticket Triage Copilot | Browser favicon |
| `frontend/components/ui/brand-mark.tsx` | Minimal inline SVG mark | Created in-repository matching favicon | Public header and authenticated sidebar |

## Stock Photography Status

- Checked date: `2026-12-09`
- Sources checked: `https://unsplash.com/s/photos/office-desk`, `https://unsplash.com/license`, and `https://www.pexels.com/license/`.
- Outcome: Both Unsplash (`/.within.website` proof-of-work gate) and Pexels (`cf-mitigated: challenge` Cloudflare gate) presented automated anti-bot challenges during verification, and no interactive browser debugging session (`DevToolsActivePort`) was attached to inspect photo pages manually.
- Resolution applied per policy: No unverified, watermarked, third-party-branded, or AI-generated photographs were downloaded or bundled into `public/images/`. Instead, the public landing page (`/`) uses a neutral CSS workflow overview surface.

| Local file | Photo page | Photographer | Source | License | Checked on | Usage |
|---|---|---|---|---|---|---|
| *(none shipped)* | *(pending owner selection if photography is desired)* | *(n/a)* | *(n/a)* | *(n/a)* | `2026-12-09` | Landing page uses neutral CSS surface |
