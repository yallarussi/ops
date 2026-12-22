// Human-IP separation for the three sites — run this in a signed-in Cloudflare dashboard tab.
// Read-only: only GraphQL analytics queries, no writes, no settings.
//
// Usage: tools cloud_browser execute-js --lease-id <lease> --tab-id <tab> --script-file scripts/human-ips.js
//
// Why it exists: the Web Analytics visitor count and the request count both count things that are
// not people (our own tooling, crawlers, and rotating proxy fleets that present as real browsers).
// This answers one question only: which IPs behaved like a person browsing a site?
//
// The filters run in stages and every stage reports how many IPs survived, so the result can be
// argued with instead of believed.

const FROM = '2026-12-15';
const TO = '2026-12-21';
const ZONES = {
  'yallarussi.com': '6b74eef29a2a5b037eb82ba0ceed5944',
  'emtehanaty.com': 'f8736e73beb3350b3d38fef9a5a12376',
  'mintkash.com': '217c7c16d325d3f28e303a73d86a64c9',
};

// thresholds
const MIN_MINUTES = 2;        // activity in at least this many distinct minutes
const MIN_PATHS = 2;          // at least this many distinct pages
const MAX_PATHS_PER_MIN = 3;  // faster than this is a crawler, not a reader
const MAX_PAGEVIEWS = 60;     // a week of one person on one site

// our own tooling: these are us, not an audience
const OUR_IPS = ['86.226.135.5'];
const OUR_UA = ['yallarussi', 'site-check', 'verify/1.0', 'live-tree-check', 'sitemap-check',
  'canonical audit', 'mintkashops', 'mintkashsmoke', 'emtehanaty-thumb', 'instinctbot',
  'site-mirror', 'competitor', 'hreflang'];

// automation and crawlers
const BOT_UA = ['headless', 'puppeteer', 'nexus 5x', 'iphone os 13_2_3', 'bot', 'crawl', 'spider',
  'scan', 'curl', 'wget', 'python', 'go-http', 'httpclient', 'java/', 'okhttp', 'node-fetch',
  'axios', 'mj12', 'semrush', 'ahrefs', 'lighthouse', 'facebookexternalhit', 'slurp', 'yandex',
  'bingpreview', 'applebot', 'gptbot', 'claude', 'perplexity', 'ccbot', 'bytespider', 'petalbot',
  'dataforseo', 'screaming', 'sitebulb', 'serpstat', 'uptime', 'pingdom', 'statuscake', 'monitor',
  'checker', 'validator', 'fetcher', 'phantom', 'scrapy', 'dalvik', 'mozlila', 'google-firebase',
  'dataprovider', 'mozilla/5.0 (compatible)',
  'mozilla/5.0 (windows nt 10.0; win64; x64) applewebkit/537.36 (khtml, like gecko)',
  'mozilla/5.0 (linux; android 6.0.1'];

// cloud, hosting and proxy ranges. Not exhaustive: anything left here still has to pass the
// behaviour test, and the reading step at the end is where a US "Mac Chrome" on an Egyptian
// exam site gets thrown out.
const CLOUD = ['34.', '35.', '23.', '3.', '13.', '18.', '52.', '54.', '16.', '44.', '45.138.',
  '146.103.', '146.59.', '146.70.', '139.99.', '149.56.', '157.245.', '64.70.115.', '142.250.',
  '172.217.', '66.249.', '40.77.', '2a01:4f8', '2001:41d0', '2a06:', '2402:1f00', '203.205.',
  '8.230.', '32.18', '100.5', '100.58', '106.219.', '151.241.', '103.4.', '57.131.', '59.14.',
  '133.242.', '80.47.'];

function has(ua, list) {
  const s = (ua || '').toLowerCase();
  for (let i = 0; i < list.length; i++) { if (s.indexOf(list[i]) >= 0) return true; }
  return false;
}
function browserUa(ua) {
  return /(Chrome\/\d{2,3}|Version\/\d+\.\d+(\.\d+)? .*Safari|Firefox\/\d+|Edg\/\d+)/.test(ua || '');
}
function isCloud(ip) {
  for (let i = 0; i < CLOUD.length; i++) { if (ip.indexOf(CLOUD[i]) === 0) return true; }
  return false;
}
function days(from, to) {
  const out = [];
  let d = new Date(from + 'T00:00:00Z');
  const end = new Date(to + 'T00:00:00Z');
  while (d <= end) { out.push(d.toISOString().slice(0, 10)); d = new Date(d.getTime() + 86400000); }
  return out;
}

async function post(q, v) {
  const r = await fetch('/api/v4/graphql', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({query: q, variables: v})});
  const t = await r.text();
  try { return JSON.parse(t); } catch (e) { return {errors: [{message: 'non-json ' + r.status}]}; }
}

// per IP per minute per path, HTML responses only: this is what a session looks like
async function activity(z, day) {
  const Q = 'query($z:String!,$s:Time,$u:Time){viewer{zones(filter:{zoneTag:$z}){httpRequestsAdaptiveGroups(limit:10000,filter:{datetime_geq:$s,datetime_leq:$u,edgeResponseContentTypeName:"html"},orderBy:[count_DESC]){count dimensions{clientIP datetimeMinute clientRequestPath}}}}}';
  const j = await post(Q, {z: z, s: day + 'T00:00:00Z', u: day + 'T23:59:59Z'});
  if (j.errors) return {error: j.errors.map(function (e) { return e.message; }).slice(0, 1)[0]};
  const zone = (((j.data || {}).viewer || {}).zones || [{}])[0] || {};
  return {rows: zone.httpRequestsAdaptiveGroups || []};
}

// who the IP says it is
async function identity(z) {
  const Q = 'query($z:String!,$s:Time,$u:Time){viewer{zones(filter:{zoneTag:$z}){httpRequestsAdaptiveGroups(limit:10000,filter:{datetime_geq:$s,datetime_leq:$u,edgeResponseContentTypeName:"html"},orderBy:[count_DESC]){count dimensions{clientIP userAgent clientCountryName}}}}}';
  const j = await post(Q, {z: z, s: FROM + 'T00:00:00Z', u: TO + 'T23:59:59Z'});
  if (j.errors) return {error: j.errors.map(function (e) { return e.message; }).slice(0, 1)[0]};
  const zone = (((j.data || {}).viewer || {}).zones || [{}])[0] || {};
  return {rows: zone.httpRequestsAdaptiveGroups || []};
}

const out = {from: FROM, to: TO,
  read_first: [
    'Every number here is an IP count. It is not a visitor count and not a head count.',
    'passed lists IPs that behaved like a person: a real browser user agent, human pace, not our tooling, ' +
    'not a crawler, not a cloud or proxy range. Read the list, do not just take its length.',
    'A shared carrier NAT IP can carry a person and our own browser at once, so a passing IP is evidence ' +
    'of a person, not proof of one.',
  ],
  thresholds: {MIN_MINUTES: MIN_MINUTES, MIN_PATHS: MIN_PATHS,
  MAX_PATHS_PER_MIN: MAX_PATHS_PER_MIN, MAX_PAGEVIEWS: MAX_PAGEVIEWS}, sites: {}};

for (const name of Object.keys(ZONES)) {
  const z = ZONES[name];
  const idn = await identity(z);
  const ipUa = {}, ipCountry = {};
  for (const g of (idn.rows || [])) {
    const ip = g.dimensions.clientIP;
    if (!ipUa[ip]) { ipUa[ip] = {}; }
    ipUa[ip][g.dimensions.userAgent] = 1;
    ipCountry[ip] = g.dimensions.clientCountryName;
  }
  const ipMinutes = {}, ipPaths = {}, ipPv = {};
  const truncated = [];
  for (const day of days(FROM, TO)) {
    const a = await activity(z, day);
    if (a.error) { truncated.push(day + ': ' + a.error); continue; }
    if ((a.rows || []).length >= 10000) truncated.push(day + ': row limit hit');
    for (const g of (a.rows || [])) {
      const ip = g.dimensions.clientIP;
      if (!ipMinutes[ip]) { ipMinutes[ip] = {}; }
      ipMinutes[ip][g.dimensions.datetimeMinute] = 1;
      if (!ipPaths[ip]) { ipPaths[ip] = {}; }
      ipPaths[ip][g.dimensions.clientRequestPath] = 1;
      ipPv[ip] = (ipPv[ip] || 0) + g.count;
    }
  }
  const stage = {two_minutes_two_paths: 0, not_tooling_or_bot_ua: 0, browser_ua: 0, not_cloud: 0, human_pace: 0};
  const passed = [];
  for (const ip of Object.keys(ipMinutes)) {
    const minutes = Object.keys(ipMinutes[ip]).length;
    const paths = Object.keys(ipPaths[ip]).length;
    if (minutes < MIN_MINUTES || paths < MIN_PATHS) continue;
    stage.two_minutes_two_paths++;
    const ua = Object.keys(ipUa[ip] || {}).join(' | ');
    if (OUR_IPS.indexOf(ip) >= 0 || has(ua, OUR_UA) || has(ua, BOT_UA)) continue;
    stage.not_tooling_or_bot_ua++;
    if (!browserUa(ua)) continue;
    stage.browser_ua++;
    if (isCloud(ip)) continue;
    stage.not_cloud++;
    if (paths > MAX_PATHS_PER_MIN * minutes || ipPv[ip] > MAX_PAGEVIEWS) continue;
    stage.human_pace++;
    passed.push({ip: ip, country: ipCountry[ip] || '', minutes: minutes, paths: paths,
      pageviews: ipPv[ip], ua: ua.slice(0, 140)});
  }
  passed.sort(function (a, b) { return b.pageviews - a.pageviews; });
  out.sites[name] = {stage: stage, days_truncated: truncated, passed: passed};
}
return out;
