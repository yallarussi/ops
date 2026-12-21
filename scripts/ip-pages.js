// Page depth per IP: run in a signed-in Cloudflare dashboard tab, feed the result to
// scripts/ip-pages.py. Read-only GraphQL.
// "Read" = an IP that opened more than one page in the same day. One page and gone is a search
// result, not a reader. That is the difference this dump exists to measure.
const DAY = '2026-12-20';
const ZONES = {
  'yallarussi.com': '6b74eef29a2a5b037eb82ba0ceed5944',
  'emtehanaty.com': 'f8736e73beb3350b3d38fef9a5a12376',
  'mintkash.com': '217c7c16d325d3f28e303a73d86a64c9',
};
const since = DAY + 'T00:00:00Z';
const until = DAY + 'T23:59:59Z';
const Q = 'query($z:String!,$s:Time,$u:Time){viewer{zones(filter:{zoneTag:$z}){httpRequestsAdaptiveGroups(limit:1000,filter:{datetime_geq:$s,datetime_leq:$u,edgeResponseContentTypeName:"html"},orderBy:[count_DESC]){count dimensions{clientIP clientRequestPath}}}}}';

async function gql(z) {
  const r = await fetch('/api/v4/graphql', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({query: Q, variables: {z, s: since, u: until}}),
  });
  const j = await r.json();
  if (j.errors) return {error: j.errors.map((e) => e.message).slice(0, 1)};
  const zone = (((j.data || {}).viewer || {}).zones || [{}])[0] || {};
  return {groups: zone.httpRequestsAdaptiveGroups || []};
}

const out = {day: DAY, sites: {}};
for (const [name, z] of Object.entries(ZONES)) {
  const r = await gql(z);
  out.sites[name] = r.error ? {error: r.error[0]} : {
    pairs: r.groups.map((g) => ({n: g.count, ip: g.dimensions.clientIP, path: g.dimensions.clientRequestPath})),
  };
}
return out;
