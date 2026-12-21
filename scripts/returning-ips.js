// Returning-IP dump: run in a signed-in Cloudflare dashboard tab, feed the result to
// scripts/returning-ips.py. Read-only GraphQL, no writes.
// "Returning" = an IP seen on two or more different days in the window. That is the number that
// separates an audience from pass-through: 700 IPs at one request each are traffic, not readers.
// Usage: tools cloud_browser execute-js --lease-id <lease> --tab-id 1 --script-file scripts/returning-ips.js
const END = '2026-12-20';   // last day of the window, inclusive
const DAYS = 7;
const ZONES = {
  'yallarussi.com': '6b74eef29a2a5b037eb82ba0ceed5944',
  'emtehanaty.com': 'f8736e73beb3350b3d38fef9a5a12376',
  'mintkash.com': '217c7c16d325d3f28e303a73d86a64c9',
};
const Q = 'query($z:String!,$s:Time,$u:Time){viewer{zones(filter:{zoneTag:$z}){httpRequestsAdaptiveGroups(limit:500,filter:{datetime_geq:$s,datetime_leq:$u},orderBy:[count_DESC]){count dimensions{clientIP}}}}}';

async function gql(z, since, until) {
  const r = await fetch('/api/v4/graphql', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({query: Q, variables: {z, s: since, u: until}}),
  });
  const j = await r.json();
  if (j.errors) return {error: j.errors.map((e) => e.message).slice(0, 1)};
  const zone = (((j.data || {}).viewer || {}).zones || [{}])[0] || {};
  return {groups: zone.httpRequestsAdaptiveGroups || []};
}

const end = new Date(END + 'T00:00:00Z');
const out = {end: END, days: DAYS, sites: {}};
for (const [name, z] of Object.entries(ZONES)) {
  const days = {};
  for (let i = DAYS - 1; i >= 0; i--) {
    const d = new Date(end.getTime() - i * 86400000);
    const key = d.toISOString().slice(0, 10);
    const r = await gql(z, key + 'T00:00:00Z', key + 'T23:59:59Z');
    days[key] = r.error ? {error: r.error[0]} : r.groups.map((g) => ({ip: g.dimensions.clientIP, n: g.count}));
  }
  out.sites[name] = days;
}
return out;
