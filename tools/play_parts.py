import re
def desk():
    g = page(1440, 900); shot(g, 'd-start'); g.keyboard.press('Tab'); say(g, 'first focus', 'document.activeElement.id || document.activeElement.textContent')
    g.click('#start-job'); g.wait_for_timeout(500); shot(g, 'd-t0'); g.wait_for_timeout(1500); shot(g, 'd-t2')
    g.keyboard.down('w'); g.wait_for_timeout(2500); g.keyboard.up('w'); shot(g, 'd-ride')
    g.keyboard.press('Escape'); g.wait_for_timeout(300); shot(g, 'd-menu'); say(g, 'focus in menu', 'document.activeElement.id || document.activeElement.tagName')
    g.focus('#m-b'); g.keyboard.press('ArrowDown'); say(g, 'arrow down in the vehicle list', "document.getElementById('m-b').value"); g.focus('#m-go'); g.keyboard.press('Space'); say(g, 'space on Keep riding closes the menu', "document.getElementById('menu').hidden")
    if not g.evaluate("document.getElementById('menu').hidden"): g.keyboard.press('Escape')
    g.keyboard.press('m'); g.wait_for_timeout(900); shot(g, 'd-map'); g.mouse.move(720, 450); g.mouse.wheel(0, -900); g.wait_for_timeout(300); shot(g, 'd-map2'); g.mouse.wheel(0, 3000); g.wait_for_timeout(300); shot(g, 'd-map0')
    say(g, 'before click', '[__ride.game.state, __ride.game.target?.name, __ride.bike.pos.x|0, __ride.bike.pos.z|0].join()'); g.mouse.click(500, 300); g.wait_for_timeout(2500); say(g, 'after click', '[__ride.game.state, __ride.game.target?.name, __ride.bike.pos.x|0, __ride.bike.pos.z|0].join()'); shot(g, 'd-after')
def phone_at(w, h, n, notch=None):
    g = page(w, h, True, notch=notch); shot(g, n + '-start'); g.tap('#start-job'); g.wait_for_timeout(500); shot(g, n + '-t0'); g.wait_for_timeout(1700); shot(g, n + '-t2')
    g.evaluate("__ride.game.ui.sight(['Transfiguration Cathedral', 0, 0, 0, 'Built for the Minorite friars in the 18th century, today the Greek Catholic cathedral.'], 12, 26)"); g.wait_for_timeout(400); shot(g, n + '-sight'); g.wait_for_timeout(6600)
    g.evaluate("(() => { const G = __ride.game; G.money = 1284; G.found = new Set([1,2,3]); G.state = 'deliver'; G.goods = 'a birthday cake'; G.target = { ...G.target, name: 'Farmacia Sfântul Gheorghe Mărăști' }; G.left = 95; G.total = 200; G.len = 900; G.up = 34; G.took = 9; G.veh = __ride.bike.ride; G.damage = .68; G.climb = 34; G.ui.stats(G); G.ui.job(G); })()"); g.wait_for_timeout(300); shot(g, n + '-deliver')
    g.tap('#b-menu'); g.wait_for_timeout(300); shot(g, n + '-menu'); g.evaluate("document.getElementById('menu').scrollTop = 9999"); g.wait_for_timeout(100); shot(g, n + '-menu2'); g.evaluate("document.getElementById('menu').scrollTop = 0"); g.tap('#m-go')
    g.tap('#b-map'); g.wait_for_timeout(900); shot(g, n + '-map'); g.tap('#map-in'); g.tap('#map-in'); g.wait_for_timeout(300); shot(g, n + '-map2'); g.tap('#map-x')
    # beside a stop, in free ride
    g.evaluate("(async () => { __ride.game.toggle(); const s = __ride.city.transitLive.stops.find((q) => /Memorandumului|Unirii/.test(q[2])) || __ride.city.transitLive.stops[0]; await __ride.place(s[0], s[1]); __ride.bike.v = 0; })()"); g.wait_for_timeout(1500); shot(g, n + '-stop')
def p390(): phone_at(390, 750, 'p390')
def p360(): phone_at(360, 640, 'p360')
def land(): phone_at(750, 390, 'land')
def notch(): phone_at(844, 390, 'notch', (0, 47, 21, 47))
def notchp(): phone_at(393, 852, 'notchp', (59, 0, 34, 0))
def blocked():
    g = page(1000, 700, block=True); say(g, 'evening?', "document.getElementById('start-time').textContent"); g.click('#start-time'); g.wait_for_timeout(800); ready(g); say(g, 'after the click', "document.getElementById('start-time').textContent + ' ' + location.search")
    g.click('#start-free'); g.wait_for_timeout(1500); say(g, 'runs', '__ride.game.state + __ride.game.found.size')
RIDE = '''async (want, max = 400) => { const R = __ride, G = R.game, n = G.jobs, f = G.fails || 0; R.auto = true; for (let i = 0; i < max && G.state !== want && G.jobs === n && (G.fails || 0) === f; i++) { R.sim(1); R.tiles.update(R.bike.pos.x, R.bike.pos.z, 9); let k = 0; do { await new Promise((r) => setTimeout(r, 8)); R.tiles.update(R.bike.pos.x, R.bike.pos.z, 9); } while (!R.tiles.loaded(R.bike.pos.x, R.bike.pos.z) && k++ < 400); } R.auto = false; for (const k in R.inp) R.inp[k] = 0; return G.state; }'''
ST = "(() => { const G = __ride.game, T = document.getElementById('toast'); return JSON.stringify({ st: G.state, to: G.target?.name, left: Math.round(G.left), total: Math.round(G.total), dist: Math.round(G.dist), jobs: G.jobs, lei: G.money, day: G.day, fast: G.fast, parcel: __ride.bike.box.visible, pos: [__ride.bike.pos.x | 0, __ride.bike.pos.z | 0], toast: T.classList.contains('on') && [...T.children].map((e) => e.textContent) }); })()"
def flow():
    g = page(1280, 800); g.keyboard.press('Enter'); g.wait_for_timeout(300); say(g, 'Enter starts', "document.getElementById('loading').hidden"); g.keyboard.press('e'); g.wait_for_timeout(300); say(g, 'shift', ST); g.wait_for_timeout(4000); say(g, 'later', ST)
    g.evaluate(RIDE, 'deliver'); g.wait_for_timeout(200); say(g, 'picked up', ST); shot(g, 'f-pick'); g.keyboard.press('v'); g.keyboard.press('v'); g.keyboard.press('v'); g.wait_for_timeout(300); say(g, 'by motorcycle', ST); g.keyboard.press('v'); g.wait_for_timeout(200); say(g, 'by bike again', ST); g.keyboard.press('r'); g.wait_for_timeout(300); say(g, 'after R', ST)
    g.evaluate(RIDE, 'x'); g.wait_for_timeout(400); say(g, 'delivered', ST); shot(g, 'f-done')
    g.evaluate("__ride.game.damage = 0"); g.evaluate(RIDE, 'deliver'); g.keyboard.press('m'); g.wait_for_timeout(700); shot(g, 'f-map'); g.keyboard.press('ArrowRight'); g.keyboard.press('+'); g.mouse.click(400, 300); g.wait_for_timeout(200); shot(g, 'f-pin'); say(g, 'pin', "document.getElementById('map-note').textContent"); g.click('#map-go'); g.wait_for_timeout(2500); say(g, 'after the jump', ST)
    g.keyboard.press('Escape'); g.wait_for_timeout(200); shot(g, 'f-menu'); say(g, 'focus', 'document.activeElement.id'); g.keyboard.press('Tab'); g.keyboard.press('Tab'); g.keyboard.press('Tab'); say(g, 'third tab', 'document.activeElement.id'); g.focus('#m-b'); g.keyboard.press('ArrowDown'); say(g, 'arrow in the list', "document.getElementById('m-b').value"); g.focus('#m-go'); g.keyboard.press('Space'); say(g, 'space closes', "document.getElementById('menu').hidden")
    g.keyboard.press('Escape'); g.click('#m-dg'); g.wait_for_timeout(3000); say(g, 'round of the day', ST); shot(g, 'f-day'); g.keyboard.press('Escape'); g.select_option('#m-t', 'evening'); g.wait_for_timeout(1500); ready(g); say(g, 'evening, same place', ST); say(g, 'address', 'location.search + document.getElementById("m-t").value'); shot(g, 'f-eve'); g.click('#start-free'); g.wait_for_timeout(1500); shot(g, 'f-eve2')
def round3():
    g = page(1280, 800); g.click('#start-free'); g.keyboard.press('Escape'); g.click('#m-dg'); g.wait_for_timeout(3000); say(g, 'start', ST)
    for i in range(3): g.evaluate(RIDE, 'deliver'); g.evaluate(RIDE, 'x'); g.wait_for_timeout(300); say(g, 'delivery', ST); g.wait_for_timeout(5000); say(g, 'then', ST); shot(g, f'r-{i}')
    g.keyboard.press('Escape'); g.wait_for_timeout(200); shot(g, 'r-menu'); g.reload(); ready(g); say(g, 'saved', ST)
def fair():
    g = page(640, 360, query='?q=low'); g.click('#start-free')
    for v in os.environ.get('RIDES', 'bike ebike scooter moto').split():
        say(g, v, '''(async () => { const R = __ride, G = R.game, ride = %s, o = []; document.querySelector('#m-b').value = '%s'; document.querySelector('#m-b').onchange({ target: { value: '%s' } }); for (const [x, z] of [[683, 2229], [-283, 1589], [2100, 389], [-20, 60], [-2600, 1500]]) { await R.place(x, z); G.state !== 'idle' && G.toggle(); G.toggle(); await ride('deliver', 200); if (G.state !== 'deliver') { o.push('no pickup'); continue; } const j = G.jobs, L = G.len, T = G.total, u = G.up; let why = '-'; const F = G.fail.bind(G); G.fail = (q) => { why = `${q} with ${Math.round(G.left)} s left`; F(q); }; R.dbg.log.length = 0; const m = G.summary.bind(G); let got = null; G.summary = (...a) => { got = { left: Math.round(G.left), sum: a[0] }; m(...a); }; await ride('x', 420); delete G.summary; delete G.fail; o.push(`${Math.round(L)} m ${u} up in ${got ? T - got.left : why} of ${T} s${got ? `, ${got.sum} lei` : ''}, stuck ${R.dbg.log.filter((q) => typeof q[0] === 'number').length}`); } return o.join(' | '); })()''' % (RIDE, v, v))
SIGHTS = '[' + re.search(r'export const SIGHTS = \[(.*?)\n\];', open('/w/src/game.js').read(), re.S).group(1) + ']'
def sights():
    # is every landmark's circle open to a rider? walks from the nearest street towards it through the collision shapes
    g = page(640, 360, query='?q=low'); g.click('#start-free')
    say(g, 'landmarks a rider cannot get to', '''(async () => { const R = __ride, S = %s, out = []; for (const s of S) { await R.place(s[1], s[2]); const p = R.bike.pos; let d = Math.hypot(s[1] - p.x, s[2] - p.z), from = d; for (let i = 0; i < 400 && d > s[3]; i++) { const m = R.phys.move(p, (s[1] - p.x) / d * .2, (s[2] - p.z) / d * .2, R.bike.y); p.x += m.x; p.z += m.z; R.bike.y = p.y = R.city.ground.top(p.x, p.z); d = Math.hypot(s[1] - p.x, s[2] - p.z); } if (from > s[3]) out.push(`${s[0]}: street ${Math.round(from)} m away, circle ${s[3]} m, got to ${d.toFixed(1)} m`); } return out.join(' | ') || 'none'; })()''' % SIGHTS)
def blank():
    # frames without a picture while the resolution adapts (DIST=dist2 for the old build)
    g = page(2560, 1440, query='?q=high'); g.click('#start-free'); say(g, 'empty frames', """(async () => { const R = __ride, c = R.renderer.getContext(), px = new Uint8Array(4); let n = 0, bad = 0, sizes = new Set(); const t = performance.now(); while (performance.now() - t < 12000) { await new Promise((r) => requestAnimationFrame(r)); c.bindFramebuffer(c.FRAMEBUFFER, null); c.readPixels(c.drawingBufferWidth / 2 | 0, c.drawingBufferHeight / 2 | 0, 1, 1, c.RGBA, c.UNSIGNED_BYTE, px); n++; if (!px[0] && !px[1] && !px[2]) bad++; sizes.add(c.drawingBufferWidth); } return `${bad} of ${n}, widths ${[...sizes]}`; })()""")
