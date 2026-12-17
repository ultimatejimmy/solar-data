# Home Assistant: nightly Enphase upload

Every night at 00:05, Home Assistant sends the Enphase lifetime energy counters to this repo.
The "Refresh data and deploy" workflow turns them into daily production, per-panel output and
monthly home use, then redeploys the site. The dashboard's "Day by day", "Panel health" and
"Where your solar goes" sections appear once data has arrived.

## Set up (about 10 minutes)

1. **Enable the per-panel sensors.** Settings → Devices & services → Enphase Envoy → each
   "Inverter …" device → enable **Lifetime energy production** (it's off by default).
   Tip: Settings → Entities, search "lifetime energy production", select all, Enable.
2. **Create a GitHub token.** github.com → Settings → Developer settings → Fine-grained tokens →
   Generate new token. Repository access: **Only select repositories → solar-data**.
   Permissions: **Contents: Read and write** (nothing else). Set an expiry and a calendar
   reminder to renew it.
3. **Add the token to `secrets.yaml`:**
   ```yaml
   solar_dashboard_github_token: "Bearer github_pat_XXXXXXXX"
   ```
4. **Install the package.** In `configuration.yaml`:
   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```
   then copy `solar_dashboard.yaml` to `<config>/packages/solar_dashboard.yaml` and restart.
5. **Test it:** Settings → Automations → "Solar dashboard: nightly upload" → ⋮ → Run actions.
   A new run should appear on the repo's Actions tab within a minute. The first night only sets
   the starting point; daily numbers start from the second night.

If an upload fails, Home Assistant shows a notification with GitHub's answer.

## What gets published

The site is public, so the upload is deliberately coarse:
- Daily **production** for the whole system and for each panel (panels are named by the last
  4 digits of the microinverter serial, so you can find them in the Enphase app).
- Home **consumption, grid import and export only once a month**. Daily home use would show
  when nobody is home, and git keeps every commit, so it is never stored daily.
