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

// Web Analytics (RUM): the only visitor count that is not a request count. A crawler that runs no
// JavaScript never appears here, which is exactly why it is the number to quote.
// Note: on this plan the RUM dataset has no userAgent / referer field. It has userAgentBrowser,
// userAgentOS, deviceType and refererHost - those are what the split uses.
const ACCOUNT = '8c551e84b4d76e31e0f0634dee2ad4a7';
const SITE_TAGS = {
  'yallarussi.com': 'aba3574b4bc94c82934bc36409c963b1',
  'emtehanaty.com': '683b8ec3cae1435eb88e68a5fa929f69',
  'mintkash.com': 'cc17feb7e5a2454683400b998316a971',
};
const RUM = 'query($a:String!,$d:Date){viewer{accounts(filter:{accountTag:$a}){rumPageloadEventsAdaptiveGroups(limit:50,filter:{date_geq:$d,date_leq:$d}){count sum{visits} dimensions{siteTag date}}}}}';
const RUM_DIM = (dim) => 'query($a:String!,$d:Date,$t:String){viewer{accounts(filter:{accountTag:$a}){rumPageloadEventsAdaptiveGroups(limit:100,filter:{date_geq:$d,date_leq:$d,siteTag:$t},orderBy:[count_DESC]){count sum{visits} dimensions{' + dim + '}}}}}';

async function rum(day) {
  const r = await fetch('/api/v4/graphql', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({query: RUM, variables: {a: ACCOUNT, d: day}}),
  });
  const j = await r.json();
  if (j.errors) return {error: j.errors.map((e) => e.message).slice(0, 1)};
  const acc = (((j.data || {}).viewer || {}).accounts || [{}])[0] || {};
  const byTag = {};
  for (const g of acc.rumPageloadEventsAdaptiveGroups || []) {
    byTag[g.dimensions.siteTag] = {pageviews: g.count, visits: (g.sum || {}).visits};
  }
  return byTag;
}

async function rumDim(day, tag, dim) {
  const r = await fetch('/api/v4/graphql', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({query: RUM_DIM(dim), variables: {a: ACCOUNT, d: day, t: tag}}),
  });
  const j = await r.json();
  if (j.errors) return {error: j.errors.map((e) => e.message).slice(0, 1)};
  const acc = (((j.data || {}).viewer || {}).accounts || [{}])[0] || {};
  return (acc.rumPageloadEventsAdaptiveGroups || []).map((g) => ({
    v: g.dimensions[dim], n: g.count, visits: (g.sum || {}).visits,
  }));
}

const out = {day: DAY, sites: {}};
const rumByTag = await rum(DAY);
for (const [name, z] of Object.entries(ZONES)) {
  const t = await gql(TOTALS, {z, d: DAY});
  const ua = await gql(DIM('userAgent', 200), {z, s: since, u: until});
  const ip = await gql(DIM('clientIP', 20), {z, s: since, u: until});
  const cc = await gql(DIM('clientCountryName', 50), {z, s: since, u: until});
  const path = await gql(DIM('clientRequestPath', 60), {z, s: since, u: until});
  const egUa = await gql(DIM_EG('userAgent', 200), {z, s: since, u: until});
  const egIp = await gql(DIM_EG('clientIP', 200), {z, s: since, u: until});
  const tag = SITE_TAGS[name];
  const wa = rumByTag.error ? {error: rumByTag.error[0]} : (rumByTag[tag] || {pageviews: null, visits: null});
  if (!wa.error && wa.visits !== undefined) wa.site_tag = tag;
  out.sites[name] = {
    totals: (t.zone && t.zone.httpRequests1dGroups) || [],
    user_agents: (ua.groups || []).map((g) => ({n: g.count, v: g.dimensions.userAgent})),
    ips: (ip.groups || []).map((g) => ({n: g.count, v: g.dimensions.clientIP})),
    countries: (cc.groups || []).map((g) => ({n: g.count, v: g.dimensions.clientCountryName})),
    paths: (path.groups || []).map((g) => ({n: g.count, v: g.dimensions.clientRequestPath})),
    eg_user_agents: (egUa.groups || []).map((g) => ({n: g.count, v: g.dimensions.userAgent})),
    eg_ips: (egIp.groups || []).map((g) => ({n: g.count, v: g.dimensions.clientIP})),
    // no zone-level referrer here: clientRefererHost answers "does not have access" on this plan
    // (2026-12-26). The referrer split is web_analytics_split.referer_host below, which is the same
    // dataset as the visit count and the one that answers "where did the visits come from".
    web_analytics: wa,
    web_analytics_split: {
      browser: await rumDim(DAY, tag, 'userAgentBrowser'),
      os: await rumDim(DAY, tag, 'userAgentOS'),
      device: await rumDim(DAY, tag, 'deviceType'),
      referer_host: await rumDim(DAY, tag, 'refererHost'),
      // Cloudflare flags some beacon hits as bot. On 2026-12-25 that was 20 of yallarussi's 23
      // visits, so "visits" alone is not the human number; this split is.
      bot: await rumDim(DAY, tag, 'bot'),
    },
  };
}
return out;
