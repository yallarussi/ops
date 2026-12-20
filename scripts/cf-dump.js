// Cloudflare numbers dump — run this in a signed-in dashboard tab, then feed the
// result to scripts/site-numbers.py --dump <file>.
// Read-only: only GraphQL analytics queries, no writes, no settings.
// Usage: tools cloud_browser execute-js --lease-id <lease> --tab-id <tab> --script-file scripts/cf-dump.js
const DAY = '2026-12-19';  // override before running
const ZONES = {
  'emtehanaty.com': 'f8736e73beb3350b3d38fef9a5a12376',
  'mintkash.com': '217c7c16d325d3f28e303a73d86a64c9',
  'yallarussi.com': '6b74eef29a2a5b037eb82ba0ceed5944',
};
const since = DAY + 'T00:00:00Z';
const until = DAY + 'T23:59:59Z';

async function gql(query, vars) {
  const r = await fetch('/api/v4/graphql', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({query, variables: vars}),
  });
  const j = await r.json();
  if (j.errors) return {error: j.errors.map((e) => e.message).slice(0, 1)};
  const zone = (((j.data || {}).viewer || {}).zones || [{}])[0] || {};
  return {groups: zone.httpRequestsAdaptiveGroups || [], zone};
}

const TOTALS = 'query($z:String!,$d:Date){viewer{zones(filter:{zoneTag:$z}){httpRequests1dGroups(limit:2,filter:{date_geq:$d,date_leq:$d}){dimensions{date} sum{requests pageViews bytes} uniq{uniques}}}}}';
const DIM = (dim, limit) => 'query($z:String!,$s:Time,$u:Time){viewer{zones(filter:{zoneTag:$z}){httpRequestsAdaptiveGroups(limit:' + limit + ',filter:{datetime_geq:$s,datetime_leq:$u},orderBy:[count_DESC]){count dimensions{' + dim + '}}}}}';
const DIM_EG = (dim, limit) => 'query($z:String!,$s:Time,$u:Time){viewer{zones(filter:{zoneTag:$z}){httpRequestsAdaptiveGroups(limit:' + limit + ',filter:{datetime_geq:$s,datetime_leq:$u,clientCountryName:"EG"},orderBy:[count_DESC]){count dimensions{' + dim + '}}}}}';

const out = {day: DAY, sites: {}};
for (const [name, z] of Object.entries(ZONES)) {
  const t = await gql(TOTALS, {z, d: DAY});
  const ua = await gql(DIM('userAgent', 200), {z, s: since, u: until});
  const ip = await gql(DIM('clientIP', 20), {z, s: since, u: until});
  const cc = await gql(DIM('clientCountryName', 50), {z, s: since, u: until});
  const path = await gql(DIM('clientRequestPath', 60), {z, s: since, u: until});
  const egUa = await gql(DIM_EG('userAgent', 200), {z, s: since, u: until});
  const egIp = await gql(DIM_EG('clientIP', 200), {z, s: since, u: until});
  const referer = await gql(DIM('referer', 60), {z, s: since, u: until});
  out.sites[name] = {
    totals: (t.zone && t.zone.httpRequests1dGroups) || [],
    user_agents: (ua.groups || []).map((g) => ({n: g.count, v: g.dimensions.userAgent})),
    ips: (ip.groups || []).map((g) => ({n: g.count, v: g.dimensions.clientIP})),
    countries: (cc.groups || []).map((g) => ({n: g.count, v: g.dimensions.clientCountryName})),
    paths: (path.groups || []).map((g) => ({n: g.count, v: g.dimensions.clientRequestPath})),
    eg_user_agents: (egUa.groups || []).map((g) => ({n: g.count, v: g.dimensions.userAgent})),
    eg_ips: (egIp.groups || []).map((g) => ({n: g.count, v: g.dimensions.clientIP})),
    referers: (referer.groups || []).map((g) => ({n: g.count, v: g.dimensions.referer})),
    referer_error: referer.error ? (referer.error[0] || 'referer unavailable') : null,
  };
}
return out;
