// KOI GARDEN ENGINE v1 — the whole garden is a pure function of its birth date, its seeds and the clock. The widget and Sanctuary share this text.
const GARDEN = { id: "kg-1921", born: 1797861600000, seed: 1921, schema: 1 }, DAY = 86400000, HOUR = 3600000;   // born: Dec 21 2026, 15:00 in Madrid. Never change
// id, variety, joins on day, grown size, temperament, preferred depth. The pictures hold each koi's own pattern (its seed)
const KOI = [["k01","kohaku",0,1,"curious",.25],["k02","showa",0,1.03,"social",.4],["k03","yamabuki",0,.98,"explorer",.15],["k04","shiroutsuri",14,.97,"calm",.45],["k05","chagoi",28,1.12,"social",.2],["k06","sanke",45,1,"curious",.3],["k07","asagi",60,.98,"shy",.6],["k08","tancho",78,.95,"calm",.3],["k09","kohaku",95,1.04,"social",.35],["k10","platinum",115,1,"explorer",.2],["k11","ochiba",138,1.05,"calm",.5],["k12","hiutsuri",160,.98,"territorial",.45],["k13","kujaku",185,1,"curious",.25],["k14","shusui",210,.94,"shy",.55],["k15","karashi",235,1.1,"social",.2],["k16","goshiki",262,.98,"calm",.5],["k17","ginrin",290,.97,"explorer",.2],["k18","kiutsuri",320,.97,"territorial",.45],["k19","doitsu",350,.96,"curious",.3],["k20","showa",395,1.06,"territorial",.4],["k21","sanke",440,1.02,"calm",.35],["k22","shiroutsuri",500,1,"explorer",.45],["k23","kohaku",560,1.08,"social",.25],["k24","tancho",640,.97,"shy",.4]]
  .map(([id, kind, joins, size, mood, deep], i) => ({ id, kind, joins, size, mood, deep, i }));
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), lerp = (a, b, t) => a + (b - a) * t, smooth = (a, b, v) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const hash = (a, b) => { let h = Math.imul(a ^ 0x9e3779b9, 0x85ebca6b) ^ Math.imul(b | 0, 0xc2b2ae35); h ^= h >>> 15; h = Math.imul(h, 0x2c1b3c6d); h ^= h >>> 12; h = Math.imul(h, 0x297a2d39); return ((h ^ (h >>> 15)) >>> 0) / 4294967296; };
const drift = (key, t) => { const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f); return lerp(hash(key, i), hash(key, i + 1), u); };   // smooth noise 0..1 in time
const ageDays = now => Math.max(0, (now - GARDEN.born) / DAY);
// THE CLOCK of the person: local hour, day of the year, and the sun at 38 N by that clock
const local = (now, zone) => { const p = {}; for (const { type, value } of new Intl.DateTimeFormat("en-US", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric" }).formatToParts(new Date(now))) p[type] = +value;
  const utc = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute), off = Math.round((utc - now) / 900000) / 4, jan = Date.UTC(p.year, 0, 1);
  return { h: p.hour + p.minute / 60, doy: Math.floor((utc - jan) / DAY), off, year: p.year }; };
const sunTimes = (doy, off) => { const dec = -.4093 * Math.cos(2 * Math.PI * (doy + 10) / 365), half = Math.acos(clamp((-.0145 - Math.sin(.663) * Math.sin(dec)) / (Math.cos(.663) * Math.cos(dec)), -1, 1)) * 12 / Math.PI, summer = off === 2 || (off < 0 && doy > 75 && doy < 305) ? 1 : 0, noon = off === 1 || off === 2 ? 13.08 + summer : 12.2 + summer; return { rise: noon - half, set: noon + half }; };
const lightAt = (now, zone) => { const c = local(now, zone), s = sunTimes(c.doy, c.off); return c.h < s.rise - .6 || c.h >= s.set + .55 ? "night" : c.h < s.rise + 1.15 ? "dawn" : c.h >= s.set - 1.25 ? "dusk" : "day"; };
// THE YEAR: 8 seasons of Kyoto and the 8 passages between them
const SEASONS = [["winter", 348], ["plum", 36], ["sakura", 80], ["spring", 105], ["rains", 156], ["summer", 196], ["autumn", 261], ["koyo", 312]];
const seasonAt = doy => { const n = SEASONS.length; let i = 0; for (let k = 0; k < n; k++) { const a = SEASONS[k][1], b = SEASONS[(k + 1) % n][1]; if (a < b ? doy >= a && doy < b : doy >= a || doy < b) i = k; }
  const a = SEASONS[i][1], b = SEASONS[(i + 1) % n][1], q = ((doy - a + 365) % 365) / ((b - a + 365) % 365); return { name: SEASONS[i][0], next: SEASONS[(i + 1) % n][0], q, key: q > .66 ? SEASONS[i][0] + "-" + SEASONS[(i + 1) % n][0] : SEASONS[i][0] }; };
const stageAt = days => days < 45 ? 0 : days < 130 ? 1 : days < 300 ? 2 : 3;
// THE WEATHER of an imagined Kyoto: slow fronts, passing cells, a wet June and dry winters. No forecast, no network
const WET = [.24, .28, .33, .36, .36, .50, .44, .33, .43, .32, .27, .24];
const front = t => .52 * drift(71, t / (4.3 * DAY)) + .30 * drift(72, t / (1.4 * DAY)) + .18 * drift(73, t / (7 * HOUR));
const skyAt = (now, zone) => { const c = local(now, zone), m = Math.min(11, Math.floor(c.doy / 30.44)), need = .735 - WET[m] * .40, f = front(now), over = f - need, cold = (c.doy > 350 || c.doy < 62) && drift(74, now / (3.1 * DAY)) > .61;
  const storm = m >= 6 && m <= 8 && c.h > 13 && c.h < 20 && drift(75, now / (9 * HOUR)) > .83, wind = drift(76, now / (15 * HOUR)) > .80;
  const kind = storm ? "storm" : over > .095 && !cold ? "rain" : over > 0 ? (cold ? "snow" : "drizzle") : over > -.055 ? "cloud" : "clear";
  const mist = c.h > 4 && c.h < 9.5 && drift(77, Math.floor(now / DAY) + .5) > (c.doy > 270 || c.doy < 90 ? .62 : .80);
  return { kind, wind: wind && (kind === "clear" || kind === "cloud"), mist, wet: kind === "storm" || kind === "rain" || kind === "drizzle" }; };
const whiteAt = (now, zone) => { for (let k = 0; k < 9; k++) if (skyAt(now - k * 2.5 * HOUR, zone).kind === "snow") return true; return false; };   // snow lies for a day
const gardenAt = (now, zone) => { const c = local(now, zone), days = ageDays(now), season = seasonAt(c.doy), sky = skyAt(now, zone), hour = lightAt(now, zone), dull = sky.wet || sky.kind === "snow" || sky.kind === "cloud", white = season.name === "winter" || season.name === "plum" ? whiteAt(now, zone) : false;
  return { days, stage: stageAt(days), season, sky, hour, light: hour === "night" ? "night" : dull ? "cloud" : hour, white, clock: c }; };
// THE POND, in points from its centre, y down. The same shore as the rendered garden
const shore = (px, py) => { const x = px / 100, y = -py / 100, a = Math.atan2(y, x), w = 1 + .03 * Math.sin(3 * a + 1.1) + .022 * Math.sin(5 * a + .4) + .014 * Math.sin(9 * a + 2); let f = 1 - Math.pow(Math.pow(Math.abs(x / (1.66 * w)), 3.3) + Math.pow(Math.abs(y / (1.66 * w)), 3.3), 1 / 3.3);
  for (const [cx, cy, r] of [[-1.62, 1.62, .93], [1.75, -1.72, .76], [1.85, 1.7, .62], [-1.8, -1.75, .66]]) f = Math.min(f, (Math.hypot(x - cx, y - cy) - r) / 1.5); return f * 150; };
const REACH = Array.from({ length: 96 }, (_, i) => { const a = i / 96 * 2 * Math.PI; let r = 40; while (r < 170 && shore(r * Math.cos(a), r * Math.sin(a)) > 8) r += 1; return r; });
const reach = a => { const q = ((a / (2 * Math.PI)) % 1 + 1) % 1 * 96, i = Math.floor(q); return lerp(REACH[i], REACH[(i + 1) % 96], q - i); };
// GROWTH: quick in youth, slow for years, never beyond a limit
const grown = (koi, now) => { const d = Math.max(0, ageDays(now) - koi.joins); return 1 - Math.exp(-Math.pow(d / 330, .86)); };
const lengthPt = (koi, now) => lerp(64 + 6 * hash(koi.i + 5, 3), 121 * koi.size, grown(koi, now)), lengthCm = (koi, now) => lerp(14 + 3 * hash(koi.i + 5, 4), 66 * koi.size, grown(koi, now));
const trust = (koi, now) => clamp((1 - Math.exp(-(ageDays(now) - koi.joins) / 40)) * ({ shy: .7, territorial: .8, calm: .9 }[koi.mood] ?? 1) + .15, 0, 1);
const owned = now => KOI.filter(k => k.joins <= ageDays(now));
// who shows today: at most `max`. A newcomer always, the others take turns, one at a time
const onStage = (now, max) => owned(now).map(k => ({ k, s: drift(500 + k.i, now / (1.7 * DAY) + k.i * .37) + (ageDays(now) - k.joins < 5 ? 2 : 0) + (k.joins === 0 ? .16 : 0) })).sort((a, b) => b.s - a.s).slice(0, max).map(e => e.k).sort((a, b) => a.i - b.i);
// SWIMMING: smooth closed curves with unrelated periods, so a place and a heading exist for every instant with no steps to replay
const PACE = { curious: 1.05, social: 1, explorer: 1.2, calm: .72, shy: .8, territorial: .85 };
const wander = (k, t) => { const s = t / 1000 * PACE[k.mood], h = n => hash(900 + k.i, n) * 6.2832, d = k.i % 2 ? 1 : -1, a = h(1) + d * s / (13.5 + 5 * hash(k.i, 9)) + .9 * Math.sin(s / 41 + h(2)) + .5 * Math.sin(s / 23 + h(3));
  let r = .60 + .27 * Math.sin(s / 31 + h(4)) + .12 * Math.sin(s / 17.3 + h(5)); r = k.mood === "explorer" ? r * .75 + .27 : k.mood === "shy" ? r * .8 + .15 : k.mood === "curious" ? r * .95 : r;
  let x = Math.cos(a) * r, y = Math.sin(a) * r; if (k.mood === "territorial") { x = x * .62 + .26 * Math.cos(h(7)); y = y * .62 + .26 * Math.sin(h(7)); } return [x, y]; };
const place = (k, t, L, team) => { let [x, y] = wander(k, t); if (k.mood === "social" && team.length > 1) { const mate = team[(team.indexOf(k) + 1) % team.length], w = .62 * smooth(.55, .8, drift(640 + k.i, t / 95000)), [mx, my] = wander(mate, t - 2600); x = lerp(x, mx, w); y = lerp(y, my, w); }
  const m = Math.hypot(x, y), q = m > .001 ? Math.min(m, 1) : 0, R = Math.max(30, reach(Math.atan2(y, x)) - 12 - L * .27); return [x / (m || 1) * q * R, y / (m || 1) * q * R]; };
const turnOf = v => Math.atan2(Math.sin(v), Math.cos(v));
const swim = (now, max, cold = false, team = onStage(now, max)) => { const fish = team.map(k => { const L = lengthPt(k, now), at = u => place(k, now + u, L, team), [x, y] = at(0), [ax, ay] = at(-350), [bx, by] = at(350), [cx, cy] = at(-2200), [dx, dy] = at(-1500), [ex, ey] = at(1500), [fx, fy] = at(2200);
    const ang = Math.atan2(by - ay, bx - ax), bend = turnOf(Math.atan2(fy - ey, fx - ex) - Math.atan2(dy - cy, dx - cx)), speed = Math.hypot(bx - ax, by - ay) / .7, deep = clamp(k.deep + .55 * (drift(700 + k.i, now / 210000) - .5) + (cold ? .22 : 0), 0, 1);
    return { k, L, x, y, ang, bend, speed, deep }; });
  for (let n = 0; n < 18; n++) for (let i = 0; i < fish.length; i++) for (let j = i + 1; j < fish.length; j++) { const a = fish[i], b = fish[j]; let bx = 0, by = 0, worst = 0;   // room between bodies: 3 discs each
    for (const p of [.2, -.12, -.42]) for (const q of [.2, -.12, -.42]) { const dx = a.x + Math.cos(a.ang) * p * a.L - b.x - Math.cos(b.ang) * q * b.L, dy = a.y + Math.sin(a.ang) * p * a.L - b.y - Math.sin(b.ang) * q * b.L, d = Math.hypot(dx, dy) || 1, o = (a.L + b.L) * .185 - d; if (o > worst) { worst = o; bx = dx / d; by = dy / d; } }
    if (worst > 0) { a.x += bx * worst * .3; a.y += by * worst * .3; b.x -= bx * worst * .3; b.y -= by * worst * .3; } }
  for (const f of fish) for (let n = 0; n < 6; n++) { const r = Math.hypot(f.x, f.y), R = Math.max(30, reach(Math.atan2(f.y, f.x)) - 9 - f.L * .24); if (r > R) { f.x *= R / r; f.y *= R / r; }
    const tx = f.x - Math.cos(f.ang) * .58 * f.L, ty = f.y - Math.sin(f.ang) * .58 * f.L, tr = Math.hypot(tx, ty), T = reach(Math.atan2(ty, tx)) - 1, hx = f.x + Math.cos(f.ang) * .32 * f.L, hy = f.y + Math.sin(f.ang) * .32 * f.L, hr = Math.hypot(hx, hy), H = reach(Math.atan2(hy, hx)) - 4;
    if (tr > T) { f.x -= tx / tr * (tr - T); f.y -= ty / tr * (tr - T); } if (hr > H) { f.x -= hx / hr * (hr - H); f.y -= hy / hr * (hr - H); } }
  return fish; };
// AT FEEDING they turn to the food; the bold come close, the shy keep back until they trust you
const gather = (fish, fx, fy, now) => { const s = fish.map(f => ({ f, a: Math.atan2(f.y - fy, f.x - fx) })).sort((p, q) => p.a - q.a), n = s.length; if (!n) return fish; const base = s[0].a; s.forEach((e, i) => { const a = lerp(e.a, base + i * 2 * Math.PI / n, .8), gap = 15 + .32 * e.f.L + (1 - trust(e.f.k, now)) * 46; e.f.x = fx + Math.cos(a) * gap; e.f.y = fy + Math.sin(a) * gap; e.f.ang = e.f.ang + turnOf(a + Math.PI - e.f.ang); e.f.deep = .05; }); return fish; };
