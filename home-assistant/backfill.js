// One-time backfill: download daily solar production from Home Assistant's long-term statistics.
//
// How to run: open Home Assistant in a desktop browser and log in, press F12 (or Cmd+Option+J on
// a Mac) to open the developer console, paste this whole file and press Enter. Some browsers ask
// you to type "allow pasting" first. It downloads enphase_backfill.csv: one row per day,
// production only (no consumption). Nothing is sent anywhere; it only reads from your own
// Home Assistant.
(async () => {
  const hass = document.querySelector("home-assistant")?.hass;
  if (!hass) throw new Error("Run this on a Home Assistant page while logged in.");
  const id = Object.keys(hass.states).find((e) => /^sensor\.envoy_\w+_lifetime_energy_production$/.test(e));
  if (!id) throw new Error("No Envoy 'Lifetime energy production' sensor found.");
  const res = await hass.callWS({
    type: "recorder/statistics_during_period",
    start_time: "2015-01-01T00:00:00Z",
    end_time: new Date().toISOString(),
    statistic_ids: [id],
    period: "day",
    types: ["change"],
    units: { energy: "kWh" },
  });
  const day = new Intl.DateTimeFormat("en-CA", { timeZone: hass.config.time_zone }); // YYYY-MM-DD
  const now = Date.now();
  const rows = (res[id] || [])
    .filter((s) => new Date(s.end).getTime() <= now && s.change != null)   // complete days only
    .map((s) => [day.format(new Date(s.start)), (Math.round(s.change * 1000) / 1000).toString()]);
  if (!rows.length) throw new Error(`No daily statistics for ${id}.`);
  const csv = "date,production_kwh\n" + rows.map((r) => r.join(",")).join("\n") + "\n";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.download = "enphase_backfill.csv";
  a.click();
  console.log(`Downloaded ${rows.length} days from ${id}: ${rows[0][0]} to ${rows[rows.length - 1][0]}`);
})();
