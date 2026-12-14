import pygame, math, random, sys, json, os
from array import array
from collections import deque

pygame.mixer.pre_init(22050, -16, 1, 512)
pygame.init()
W, H = 960, 540
try:
    screen = pygame.display.set_mode((W, H), pygame.SCALED | pygame.FULLSCREEN)
except Exception:
    screen = pygame.display.set_mode((W, H))
clock = pygame.time.Clock()
F = pygame.font.SysFont(None, 32)
FS = pygame.font.SysFont(None, 24)
FM = pygame.font.SysFont(None, 48)
FB = pygame.font.SysFont(None, 90)

TILE, MW, MH = 48, 44, 32
WORLD_W, WORLD_H = TILE * MW, TILE * MH
SAVE = "minics_save.json"

DASH_CD, SHIELD_CD, SHIELD_DUR, SLOW_CD, SLOW_DUR = 3.0, 14.0, 3.0, 20.0, 4.0
ALLY_PRICE = 1500

# ---------- کش نوشته ----------
_tc = {}


def rt(font, s, col):
    k = (id(font), s, col)
    surf = _tc.get(k)
    if surf is None:
        if len(_tc) > 400:
            _tc.clear()
        surf = font.render(s, True, col)
        _tc[k] = surf
    return surf


# ---------- صفحه لودینگ ----------
screen.fill((20, 22, 30))
_cx, _hy = W // 2, H // 2 - 10
pygame.draw.ellipse(screen, (178, 168, 146), (_cx - 90, _hy - 6, 180, 28))
pygame.draw.ellipse(screen, (120, 112, 96), (_cx - 90, _hy - 6, 180, 28), 3)
pygame.draw.ellipse(screen, (208, 198, 172), (_cx - 58, _hy - 84, 116, 98))
pygame.draw.ellipse(screen, (120, 112, 96), (_cx - 58, _hy - 84, 116, 98), 3)
pygame.draw.ellipse(screen, (232, 224, 202), (_cx - 34, _hy - 70, 34, 20))
for _dx, _dy in ((14, -50), (28, -32), (-30, -30), (-10, -18), (36, -52), (-38, -48)):
    pygame.draw.circle(screen, (185, 175, 150), (_cx + _dx, _hy + _dy), 3)
pygame.draw.ellipse(screen, (150, 70, 60), (_cx - 60, _hy - 10, 120, 18), 3)
_t = FM.render("MAMAD ANBARI GAME", True, (240, 240, 245))
screen.blit(_t, _t.get_rect(center=(W / 2, H / 2 + 50)))
pygame.display.flip()

# ---------- صدا ----------
SOUND_OK = False
sounds = {}
music_ch = None
music_snd = None
sound_on = True
last_snd = {}
RATE, CHN = 22050, 1
try:
    _fr, _fmt, _chn = pygame.mixer.get_init()
    if _fmt == -16:
        SOUND_OK = True
        RATE, CHN = _fr, _chn
except Exception:
    SOUND_OK = False


def build(fn, dur):
    n = int(RATE * dur)
    a = array('h')
    for i in range(n):
        v = fn(i / RATE)
        v = max(-1.0, min(1.0, v))
        s = int(v * 30000)
        a.append(s)
        if CHN == 2:
            a.append(s)
    return pygame.mixer.Sound(buffer=a.tobytes())


def init_sounds():
    global music_ch, music_snd, SOUND_OK
    try:
        pygame.mixer.set_num_channels(16)
        E = math.exp
        tau = math.tau
        noise = lambda: random.uniform(-1, 1)

        def sweep(f0, f1, dur, t):
            return math.sin(tau * (f0 * t + (f1 - f0) * t * t / (2 * dur)))

        sounds["shoot"] = build(lambda t: noise() * E(-t * 45) * 0.5 + math.sin(tau * 170 * t) * E(-t * 35) * 0.35, 0.12)
        sounds["big"] = build(lambda t: noise() * E(-t * 14) * 0.7 + math.sin(tau * 80 * t) * E(-t * 9) * 0.5, 0.3)
        lp = [0.0]

        def boom(t):
            lp[0] += (noise() - lp[0]) * 0.12
            return lp[0] * E(-t * 5) * 2.2 + math.sin(tau * 50 * t) * E(-t * 6) * 0.5

        sounds["boom"] = build(boom, 0.7)
        sounds["hit"] = build(lambda t: noise() * E(-t * 60) * 0.5 + math.sin(tau * 220 * t) * E(-t * 50) * 0.3, 0.08)
        sounds["pickup"] = build(lambda t: (1.0 if ((660 if t < 0.06 else 880) * t) % 1 < 0.5 else -1.0) * 0.18 * E(-t * 8), 0.18)
        sounds["hurt"] = build(lambda t: sweep(200, 70, 0.2, t) * E(-t * 8) * 0.7 + noise() * E(-t * 30) * 0.3, 0.2)
        sounds["dash"] = build(lambda t: noise() * E(-t * 12) * 0.35, 0.2)
        sounds["shield"] = build(lambda t: sweep(400, 900, 0.3, t) * 0.35, 0.3)
        sounds["slow"] = build(lambda t: sweep(900, 120, 0.45, t) * 0.4, 0.45)
        sounds["click"] = build(lambda t: math.sin(tau * 520 * t) * E(-t * 45) * 0.4, 0.06)
        sounds["warn"] = build(lambda t: math.sin(tau * 1100 * t) * 0.25 * E(-t * 10), 0.12)
        sounds["heal"] = build(lambda t: sweep(500, 1000, 0.2, t) * 0.25 * E(-t * 4), 0.2)
        sounds["roar"] = build(lambda t: sweep(160, 60, 0.4, t) * 0.5 * E(-t * 3) + noise() * E(-t * 8) * 0.25, 0.45)

        lose_notes = [(392.0, 0.0, 0.45), (370.0, 0.45, 0.45), (349.2, 0.9, 0.45), (329.6, 1.35, 1.45)]

        def lose(t):
            v = 0.0
            for f, st, d in lose_notes:
                if st <= t < st + d:
                    tn = t - st
                    fr = f * (1 - 0.07 * tn / d) if d > 1 else f
                    env = min(1.0, tn * 40) * E(-tn * 1.8)
                    v += (math.sin(tau * fr * tn) * 0.55 + math.sin(tau * fr * 0.5 * tn) * 0.35) * env
            return v * 0.8

        sounds["lose"] = build(lose, 2.9)

        note = 0.2
        chords = [(110.0, (220.0, 261.63, 329.63)), (87.31, (174.61, 220.0, 261.63)),
                  (130.81, (261.63, 329.63, 392.0)), (98.0, (196.0, 246.94, 293.66))]

        def music(t):
            idx = int(t / note)
            tn = t - idx * note
            ch = chords[(idx // 8) % 4]
            k = idx % 8
            root = ch[0] * (2 if k in (2, 5) else 1)
            b = (4 * abs((root * tn) % 1 - 0.5) - 1) * 0.28 * E(-tn * 6)
            f = ch[1][k % 3]
            l = (1.0 if (f * tn) % 1 < 0.5 else -1.0) * 0.06 * E(-tn * 9)
            return b + l

        music_snd = build(music, note * 32)
        music_ch = music_snd.play(-1)
        if music_ch:
            music_ch.set_volume(0.3)
    except Exception:
        SOUND_OK = False


if SOUND_OK:
    init_sounds()


def snd(name, vol=0.8):
    if not (SOUND_OK and sound_on):
        return
    s = sounds.get(name)
    if not s:
        return
    now = pygame.time.get_ticks()
    if now - last_snd.get(name, 0) < 40:
        return
    last_snd[name] = now
    try:
        s.set_volume(vol)
        s.play()
    except Exception:
        pass


def set_sound(on):
    global sound_on
    sound_on = on
    if music_ch:
        try:
            music_ch.set_volume(0.3 if on else 0.0)
        except Exception:
            pass


def stop_music():
    if music_snd:
        try:
            music_snd.stop()
        except Exception:
            pass


def start_music():
    global music_ch
    if SOUND_OK and music_snd:
        try:
            music_snd.stop()
            music_ch = music_snd.play(-1)
            if music_ch:
                music_ch.set_volume(0.3 if sound_on else 0.0)
        except Exception:
            pass


def play_lose_song():
    stop_music()
    s = sounds.get("lose")
    if SOUND_OK and sound_on and s:
        try:
            s.set_volume(0.9)
            s.play()
        except Exception:
            pass


def go_menu():
    global state
    state = "menu"
    s = sounds.get("lose")
    if s:
        try:
            s.stop()
        except Exception:
            pass
    start_music()


# ---------- ذخیره ----------
def load_data():
    try:
        with open(SAVE) as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


_data = load_data()
best_score = _data.get("best", 0)
sel_tank = _data.get("tank", 0)


def save_data():
    try:
        with open(SAVE, "w") as f:
            json.dump({"best": best_score, "tank": sel_tank}, f)
    except Exception:
        pass


# ---------- داده‌ها ----------
WEAPONS = {
    "Pistol":   dict(dmg=22, rate=0.28, mag=12, reload=1.0, spread=0.03, pellets=1, speed=900, color=(255, 230, 120), price=0, pierce=0, explode=0),
    "Rifle":    dict(dmg=14, rate=0.09, mag=30, reload=1.6, spread=0.07, pellets=1, speed=1000, color=(255, 200, 80), price=400, pierce=0, explode=0),
    "Shotgun":  dict(dmg=10, rate=0.75, mag=6, reload=1.8, spread=0.28, pellets=7, speed=800, color=(255, 160, 80), price=500, pierce=0, explode=0),
    "Sniper":   dict(dmg=90, rate=1.1, mag=5, reload=2.2, spread=0.005, pellets=1, speed=1800, color=(150, 230, 255), price=900, pierce=2, explode=0),
    "Launcher": dict(dmg=30, rate=1.0, mag=4, reload=2.4, spread=0.02, pellets=1, speed=600, color=(255, 120, 60), price=1200, pierce=0, explode=90),
}
WEAPON_NAMES = list(WEAPONS)

ENEMIES = {
    "grunt":    dict(hp=40, speed=95, r=15, color=(210, 70, 70), shoot=True, rate=1.4, dmg=7, score=100, money=10),
    "runner":   dict(hp=22, speed=175, r=12, color=(240, 150, 60), shoot=False, rate=0.6, dmg=9, score=120, money=12),
    "tank":     dict(hp=150, speed=55, r=22, color=(150, 60, 160), shoot=True, rate=0.9, dmg=10, score=300, money=30),
    "bomber":   dict(hp=30, speed=140, r=13, color=(240, 230, 70), shoot=False, rate=0, dmg=35, score=150, money=15),
    "sniper":   dict(hp=35, speed=85, r=13, color=(70, 200, 200), shoot=False, rate=0, dmg=28, score=220, money=22),
    "healer":   dict(hp=55, speed=105, r=14, color=(90, 230, 120), shoot=False, rate=0, dmg=6, score=250, money=25),
    "trapper":  dict(hp=45, speed=95, r=14, color=(230, 120, 200), shoot=False, rate=0, dmg=30, score=230, money=24),
    "gunner":   dict(hp=900, speed=70, r=36, color=(150, 30, 50), shoot=True, rate=0.5, dmg=10, score=2000, money=300),
    "charger":  dict(hp=1100, speed=60, r=38, color=(235, 130, 40), shoot=False, rate=0, dmg=30, score=2500, money=350),
    "summoner": dict(hp=1000, speed=55, r=34, color=(130, 70, 200), shoot=False, rate=0, dmg=9, score=3000, money=400),
}
BOSS_KINDS = ("gunner", "charger", "summoner")

UPGRADES = {
    "Health":  dict(base=150, step=100, max=5, desc="Max HP +20"),
    "Speed":   dict(base=120, step=80, max=5, desc="Move speed +8%"),
    "Ammo":    dict(base=200, step=120, max=5, desc="Magazine +20%"),
    "Damage":  dict(base=250, step=150, max=5, desc="Damage +12%"),
}

TANKS = [
    dict(name="Classic", hp=100, speed=230, dmg=1.0, rate=1.0, col=(70, 140, 240)),
    dict(name="Speedy", hp=75, speed=290, dmg=0.9, rate=0.85, col=(235, 200, 70)),
    dict(name="Heavy", hp=160, speed=190, dmg=1.1, rate=1.1, col=(125, 135, 155)),
    dict(name="Sniper", hp=80, speed=215, dmg=1.4, rate=1.2, col=(190, 90, 220)),
]
if not isinstance(sel_tank, int) or not (0 <= sel_tank < len(TANKS)):
    sel_tank = 0


# ---------- نقشه ----------
def make_map():
    g = [[0] * MW for _ in range(MH)]
    for x in range(MW):
        g[0][x] = g[MH - 1][x] = 1
    for y in range(MH):
        g[y][0] = g[y][MW - 1] = 1
    for _ in range(70):
        bx, by = random.randint(3, MW - 5), random.randint(3, MH - 5)
        w, h = random.randint(1, 4), random.randint(1, 3)
        for yy in range(by, min(by + h, MH - 2)):
            for xx in range(bx, min(bx + w, MW - 2)):
                g[yy][xx] = 1
    for y in range(MH // 2 - 3, MH // 2 + 4):
        for x in range(MW // 2 - 4, MW // 2 + 5):
            g[y][x] = 0
    return g


grid = make_map()
map_surf = None
mini_surf = None


def rebuild_map_cache():
    """نقشه و مینی‌مپ فقط یک بار برای هر نقشه کشیده می‌شن"""
    global map_surf, mini_surf
    map_surf = pygame.Surface((WORLD_W, WORLD_H))
    map_surf.fill((28, 30, 36))
    for ty in range(MH):
        for tx in range(MW):
            r = (tx * TILE, ty * TILE, TILE, TILE)
            if grid[ty][tx] == 1:
                pygame.draw.rect(map_surf, (88, 92, 105), r)
                pygame.draw.rect(map_surf, (120, 125, 140), (r[0], r[1], TILE, 6))
                pygame.draw.rect(map_surf, (60, 63, 74), r, 2)
            else:
                c = (40, 43, 50) if (tx + ty) % 2 else (44, 47, 55)
                pygame.draw.rect(map_surf, c, r)
    try:
        map_surf = map_surf.convert()
    except Exception:
        pass
    mw = 160
    mh = int(160 * MH / MW)
    mini_surf = pygame.Surface((mw, mh), pygame.SRCALPHA)
    mini_surf.fill((0, 0, 0, 120))
    sx, sy = mw / WORLD_W, mh / WORLD_H
    for ty in range(MH):
        for tx in range(MW):
            if grid[ty][tx] == 1:
                mini_surf.fill((130, 135, 150, 200),
                               (int(tx * TILE * sx), int(ty * TILE * sy), max(1, int(TILE * sx) + 1), max(1, int(TILE * sy) + 1)))


rebuild_map_cache()


def solid(x, y):
    tx, ty = int(x // TILE), int(y // TILE)
    if tx < 0 or ty < 0 or tx >= MW or ty >= MH:
        return True
    return grid[ty][tx] == 1


def blocked(x, y, r):
    return (solid(x - r, y - r) or solid(x + r, y - r) or
            solid(x - r, y + r) or solid(x + r, y + r))


def move_entity(e, dx, dy):
    """حرکت با برخورد. اگه به دیوار خورد True برمی‌گردونه"""
    hit = False
    e.x += dx
    if blocked(e.x, e.y, e.r):
        e.x -= dx
        hit = True
    e.y += dy
    if blocked(e.x, e.y, e.r):
        e.y -= dy
        hit = True
    return hit


def has_los(x1, y1, x2, y2):
    d = math.hypot(x2 - x1, y2 - y1)
    steps = int(d // 20)
    for i in range(1, steps):
        t = i / steps
        if solid(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t):
            return False
    return True


def line_clear(x1, y1, x2, y2):
    d = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(d // 16))
    for i in range(0, steps + 1):
        t = i / steps
        if solid(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t):
            return False
    return True


def wide_los(x1, y1, x2, y2, r):
    """دید با ضخامت بدنه: سه خط موازی"""
    if not line_clear(x1, y1, x2, y2):
        return False
    d = math.hypot(x2 - x1, y2 - y1) or 1
    px, py = -(y2 - y1) / d * r, (x2 - x1) / d * r
    return line_clear(x1 + px, y1 + py, x2 + px, y2 + py) and line_clear(x1 - px, y1 - py, x2 - px, y2 - py)


def bfs_path(sx, sy, gx, gy):
    """کوتاه‌ترین مسیر روی خونه‌های خالی؛ خروجی: لیست مرکز خونه‌ها"""
    start, goal = (sx, sy), (gx, gy)
    if start == goal:
        return []
    if not (0 <= gx < MW and 0 <= gy < MH) or grid[gy][gx] != 0:
        return []
    prev = {start: None}
    dq = deque([start])
    found = False
    while dq:
        c = dq.popleft()
        if c == goal:
            found = True
            break
        x, y = c
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < MW and 0 <= ny < MH and grid[ny][nx] == 0 and (nx, ny) not in prev:
                prev[(nx, ny)] = c
                dq.append((nx, ny))
    if not found:
        return []
    path = []
    c = goal
    while c != start:
        path.append(c)
        c = prev[c]
    path.reverse()
    return [(tx * TILE + TILE / 2, ty * TILE + TILE / 2) for tx, ty in path]


def open_near(x, y):
    for rad in (50, 80, 110, 150, 200):
        for k in range(8):
            a = k * math.tau / 8
            px, py = x + math.cos(a) * rad, y + math.sin(a) * rad
            if not blocked(px, py, 16):
                return px, py
    return x, y


def random_open_tile(far_from=None, min_dist=400):
    for _ in range(300):
        x = random.randint(2, MW - 3) * TILE + TILE / 2
        y = random.randint(2, MH - 3) * TILE + TILE / 2
        if blocked(x, y, 20):
            continue
        if far_from and math.hypot(x - far_from[0], y - far_from[1]) < min_dist:
            continue
        return x, y
    return WORLD_W / 2, WORLD_H / 2


# ---------- رسم تانک ----------
def turn_toward(cur, target, max_step):
    diff = (target - cur + math.pi) % math.tau - math.pi
    if diff > max_step:
        diff = max_step
    elif diff < -max_step:
        diff = -max_step
    return cur + diff


def rect_pts(x, y, ang, length, width, off_along=0.0, off_perp=0.0):
    c, s = math.cos(ang), math.sin(ang)
    cx = x + c * off_along - s * off_perp
    cy = y + s * off_along + c * off_perp
    pts = []
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        pts.append((cx + c * a * length / 2 - s * b * width / 2,
                    cy + s * a * length / 2 + c * b * width / 2))
    return pts


def draw_tank(x, y, r, body_ang, tur_ang, col, barrel=1.9, thick=0.34):
    """تانک: شنی‌ها و بدنه با جهت حرکت، برجک و لوله با جهت نشونه. نقطه دهانه لوله رو برمی‌گردونه"""
    dark = tuple(int(c * 0.5) for c in col)
    light = tuple(min(255, c + 60) for c in col)
    x, y = float(x), float(y)
    pygame.draw.circle(screen, (0, 0, 0), (int(x + 3), int(y + 4)), int(r * 1.05))
    for side in (-1, 1):
        pts = rect_pts(x, y, body_ang, r * 2.2, r * 0.55, 0, side * r * 0.8)
        pygame.draw.polygon(screen, (38, 40, 44), pts)
        pygame.draw.polygon(screen, (95, 100, 108), pts, 2)
    hull = rect_pts(x, y, body_ang, r * 1.9, r * 1.25)
    pygame.draw.polygon(screen, col, hull)
    pygame.draw.polygon(screen, dark, hull, 2)
    pygame.draw.polygon(screen, light, rect_pts(x, y, body_ang, r * 0.35, r * 1.0, r * 0.7, 0))
    ex = x + math.cos(tur_ang) * r * barrel
    ey = y + math.sin(tur_ang) * r * barrel
    bw = max(3, int(r * thick))
    pygame.draw.line(screen, dark, (x, y), (ex, ey), bw + 2)
    pygame.draw.line(screen, (205, 210, 215), (x, y), (ex, ey), bw)
    pygame.draw.circle(screen, col, (int(x), int(y)), int(r * 0.62))
    pygame.draw.circle(screen, dark, (int(x), int(y)), int(r * 0.62), 2)
    pygame.draw.circle(screen, light, (int(x - r * 0.18), int(y - r * 0.18)), max(2, int(r * 0.2)))
    return ex, ey


# ---------- افکت‌ها ----------
particles = []
shake = 0.0
rings = []
mines = []
slow_overlay = pygame.Surface((W, H), pygame.SRCALPHA)
slow_overlay.fill((60, 120, 255, 40))


def burst(x, y, color, n=8, speed=180, life=0.4, size=4):
    if len(particles) > 300:
        return
    for _ in range(n):
        a = random.uniform(0, math.tau)
        s = random.uniform(0.3, 1) * speed
        particles.append([x, y, math.cos(a) * s, math.sin(a) * s, life, life, color, size])


def update_particles(dt):
    for p in particles:
        p[0] += p[2] * dt
        p[1] += p[3] * dt
        p[2] *= 0.92
        p[3] *= 0.92
        p[4] -= dt
    particles[:] = [p for p in particles if p[4] > 0]
    for r in rings:
        r[3] -= dt
    rings[:] = [r for r in rings if r[3] > 0]


def explode(x, y, radius, dmg, player, enemies, hurt_player=True, hurt_enemies=True):
    global shake
    burst(x, y, (255, 160, 60), 30, 320, 0.6, 6)
    burst(x, y, (255, 230, 120), 15, 200, 0.4, 4)
    rings.append([x, y, radius, 0.3, 0.3])
    shake = max(shake, 14)
    snd("boom", 0.9)
    if hurt_enemies:
        for e in enemies:
            d = math.hypot(e.x - x, e.y - y)
            if d < radius + e.r:
                e.hit(dmg * (1 - d / (radius + e.r) * 0.5))
    if hurt_player:
        d = math.hypot(player.x - x, player.y - y)
        if d < radius + player.r:
            player.damage(dmg * 0.6 * (1 - d / (radius + player.r) * 0.5))


# ---------- کلاس‌ها ----------
class Player:
    def __init__(self, tank_idx=0):
        t = TANKS[tank_idx]
        self.tank = t
        self.col = t["col"]
        self.x, self.y = WORLD_W / 2, WORLD_H / 2
        self.r = 16
        self.maxhp = t["hp"]
        self.hp = t["hp"]
        self.base_speed = t["speed"]
        self.angle = 0
        self.body_ang = 0
        self.owned = ["Pistol"]
        self.wi = 0
        self.up = {k: 0 for k in UPGRADES}
        self.mags = {n: WEAPONS[n]["mag"] for n in WEAPONS}
        self.cool = 0
        self.reload_t = 0
        self.flash = 0
        self.grenades = 3
        self.money = 0
        self.invuln = 0
        self.dash_t = 0
        self.dash_cd = 0
        self.dash_dir = (1, 0)
        self.shield_t = 0
        self.shield_cd = 0
        self.slow_t = 0
        self.slow_cd = 0

    @property
    def speed(self):
        return self.base_speed * (1 + 0.08 * self.up["Speed"])

    @property
    def wname(self):
        return self.owned[self.wi]

    @property
    def w(self):
        return WEAPONS[self.wname]

    def mag_size(self, name=None):
        name = name or self.wname
        return int(WEAPONS[name]["mag"] * (1 + 0.2 * self.up["Ammo"]))

    def dmg_mult(self):
        return (1 + 0.12 * self.up["Damage"]) * self.tank["dmg"]

    def refill(self):
        for n in WEAPONS:
            self.mags[n] = self.mag_size(n)

    def swap(self, d=1):
        self.wi = (self.wi + d) % len(self.owned)
        self.reload_t = 0

    def select(self, i):
        if i < len(self.owned):
            self.wi = i
            self.reload_t = 0

    def reload(self):
        if self.reload_t <= 0 and self.mags[self.wname] < self.mag_size():
            self.reload_t = self.w["reload"]

    def damage(self, d):
        global shake
        if self.invuln > 0 or self.shield_t > 0 or self.dash_t > 0:
            return
        self.hp -= d
        shake = max(shake, 6)
        snd("hurt", 0.7)

    def use_dash(self, mv):
        if self.dash_cd > 0 or self.dash_t > 0:
            return
        d = math.hypot(mv[0], mv[1])
        if d > 0.2:
            self.dash_dir = (mv[0] / d, mv[1] / d)
        else:
            self.dash_dir = (math.cos(self.angle), math.sin(self.angle))
        self.dash_t = 0.16
        self.dash_cd = DASH_CD
        snd("dash")

    def use_shield(self):
        if self.shield_cd > 0:
            return
        self.shield_t = SHIELD_DUR
        self.shield_cd = SHIELD_CD
        snd("shield")

    def use_slow(self):
        if self.slow_cd > 0:
            return
        self.slow_t = SLOW_DUR
        self.slow_cd = SLOW_CD
        snd("slow")

    def shoot(self, bullets):
        global shake
        if self.cool > 0 or self.reload_t > 0:
            return
        if self.mags[self.wname] <= 0:
            self.reload()
            return
        self.mags[self.wname] -= 1
        w = self.w
        self.cool = w["rate"] * self.tank["rate"]
        self.flash = 0.06
        for _ in range(w["pellets"]):
            a = self.angle + random.uniform(-w["spread"], w["spread"])
            b = Bullet(self.x + math.cos(self.angle) * 28, self.y + math.sin(self.angle) * 28,
                       a, w["speed"], w["dmg"] * self.dmg_mult(), True, w["color"])
            b.pierce = w["pierce"]
            b.explode = w["explode"]
            bullets.append(b)
        shake = max(shake, 3 + w["pellets"] * 0.6 + (4 if w["explode"] else 0))
        burst(self.x + math.cos(self.angle) * 32, self.y + math.sin(self.angle) * 32, (255, 220, 120), 3, 120, 0.15, 3)
        snd("big" if (w["pellets"] > 1 or w["explode"] or w["pierce"]) else "shoot", 0.6)

    def throw_grenade(self, grenades_list):
        if self.grenades <= 0:
            return
        self.grenades -= 1
        grenades_list.append(Grenade(self.x, self.y, self.angle))

    def update(self, dt, mv):
        if self.dash_t > 0:
            self.dash_t -= dt
            self.body_ang = math.atan2(self.dash_dir[1], self.dash_dir[0])
            move_entity(self, self.dash_dir[0] * 820 * dt, self.dash_dir[1] * 820 * dt)
            burst(self.x, self.y, (120, 180, 255), 1, 20, 0.25, 6)
        else:
            d = math.hypot(*mv)
            if d > 1:
                mv = (mv[0] / d, mv[1] / d)
            if d > 0.1:
                self.body_ang = turn_toward(self.body_ang, math.atan2(mv[1], mv[0]), 9 * dt)
            move_entity(self, mv[0] * self.speed * dt, mv[1] * self.speed * dt)
        self.cool -= dt
        self.flash -= dt
        self.invuln -= dt
        self.shield_t -= dt
        self.slow_t -= dt
        self.dash_cd = max(0, self.dash_cd - dt)
        self.shield_cd = max(0, self.shield_cd - dt)
        self.slow_cd = max(0, self.slow_cd - dt)
        if self.reload_t > 0:
            self.reload_t -= dt
            if self.reload_t <= 0:
                self.mags[self.wname] = self.mag_size()

    def draw(self, cx, cy):
        px, py = int(self.x - cx), int(self.y - cy)
        ex, ey = draw_tank(px, py, self.r, self.body_ang, self.angle, self.col)
        if self.flash > 0:
            pygame.draw.circle(screen, (255, 240, 160), (int(ex), int(ey)), 10)
        if self.shield_t > 0 and (self.shield_t > 1 or int(self.shield_t * 10) % 2 == 0):
            pygame.draw.circle(screen, (110, 220, 255), (px, py), self.r + 14, 3)


class Ally:
    """یار هوشمند: دور موانع با BFS می‌ره، گیر نمی‌کنه، به دشمن شلیک می‌کنه"""

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.r = 15
        self.maxhp = self.hp = 150
        self.speed = 215
        self.angle = 0.0
        self.body_ang = 0.0
        self.cool = 0.5
        self.path = []
        self.path_t = 0.0
        self.tgt = None
        self.tgt_t = 0.0
        self.direct = False
        self.dir_t = 0.0
        self.chk_t = 0.0
        self.last = (x, y)
        self.stuck = 0.0
        self.flash = 0.0
        self.hitflash = 0.0

    def hurt(self, d):
        self.hp -= d
        self.hitflash = 0.08

    def pick_target(self, enemies):
        best, bd = None, 620
        for e in enemies:
            if e.hp <= 0:
                continue
            d = math.hypot(e.x - self.x, e.y - self.y)
            if d < bd and has_los(self.x, self.y, e.x, e.y):
                best, bd = e, d
        self.tgt = best

    def teleport(self, player):
        burst(self.x, self.y, (90, 205, 125), 8, 140, 0.4, 4)
        self.x, self.y = open_near(player.x, player.y)
        self.path = []
        self.stuck = 0.0
        self.path_t = 0.0
        self.last = (self.x, self.y)
        burst(self.x, self.y, (90, 205, 125), 8, 140, 0.4, 4)

    def update(self, dt, player, enemies, bullets):
        self.hitflash -= dt
        self.flash -= dt
        self.cool -= dt
        self.tgt_t -= dt
        if self.tgt_t <= 0:
            self.tgt_t = 0.15
            self.pick_target(enemies)
        tgt = self.tgt if (self.tgt is not None and self.tgt.hp > 0) else None

        dxp, dyp = player.x - self.x, player.y - self.y
        dp = math.hypot(dxp, dyp)
        if dp > 1100:
            self.teleport(player)
            dxp, dyp = player.x - self.x, player.y - self.y
            dp = math.hypot(dxp, dyp)
        want = dp > (330 if tgt else 190)

        if want:
            self.dir_t -= dt
            if self.dir_t <= 0:
                self.dir_t = 0.2
                self.direct = wide_los(self.x, self.y, player.x, player.y, self.r + 2)
            ux = uy = 0.0
            if self.direct:
                ux, uy = dxp / dp, dyp / dp
                self.path = []
            else:
                self.path_t -= dt
                if self.path_t <= 0 or not self.path:
                    self.path_t = 0.5
                    self.path = bfs_path(int(self.x // TILE), int(self.y // TILE),
                                         int(player.x // TILE), int(player.y // TILE))
                while self.path:
                    wx, wy = self.path[0]
                    d = math.hypot(wx - self.x, wy - self.y)
                    if d < 10:
                        self.path.pop(0)
                    else:
                        ux, uy = (wx - self.x) / d, (wy - self.y) / d
                        break
            if ux or uy:
                self.body_ang = turn_toward(self.body_ang, math.atan2(uy, ux), 8 * dt)
                move_entity(self, ux * self.speed * dt, uy * self.speed * dt)

        # تشخیص گیر کردن
        self.chk_t += dt
        if self.chk_t >= 0.5:
            self.chk_t = 0.0
            if want and math.hypot(self.x - self.last[0], self.y - self.last[1]) < 6:
                self.stuck += 0.5
                self.path_t = 0.0
                if self.stuck >= 1.0:
                    tx, ty = int(self.x // TILE), int(self.y // TILE)
                    if 0 <= tx < MW and 0 <= ty < MH and grid[ty][tx] == 0:
                        self.x, self.y = tx * TILE + TILE / 2, ty * TILE + TILE / 2
                if self.stuck >= 2.5:
                    self.teleport(player)
            else:
                self.stuck = 0.0
            self.last = (self.x, self.y)

        # نشونه و شلیک
        if tgt:
            ta = math.atan2(tgt.y - self.y, tgt.x - self.x)
            self.angle = turn_toward(self.angle, ta, 12 * dt)
            diff = abs((ta - self.angle + math.pi) % math.tau - math.pi)
            if self.cool <= 0 and diff < 0.25:
                a = self.angle + random.uniform(-0.04, 0.04)
                bullets.append(Bullet(self.x + math.cos(self.angle) * 26, self.y + math.sin(self.angle) * 26,
                                      a, 850, 13, True, (130, 255, 170)))
                self.cool = 0.32
                self.flash = 0.05
                snd("shoot", 0.25)
        else:
            self.angle = turn_toward(self.angle, self.body_ang, 6 * dt)

    def draw(self, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        col = (255, 255, 255) if self.hitflash > 0 else (90, 205, 125)
        ex, ey = draw_tank(x, y, self.r, self.body_ang, self.angle, col)
        if self.flash > 0:
            pygame.draw.circle(screen, (200, 255, 210), (int(ex), int(ey)), 8)
        w = self.r * 2
        pygame.draw.rect(screen, (60, 60, 65), (x - self.r, y - self.r - 12, w, 4))
        pygame.draw.rect(screen, (120, 240, 160), (x - self.r, y - self.r - 12, w * max(self.hp, 0) / self.maxhp, 4))


class Bullet:
    def __init__(self, x, y, a, speed, dmg, friendly, color):
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(a) * speed, math.sin(a) * speed
        self.dmg, self.friendly, self.color = dmg, friendly, color
        self.alive = True
        self.life = 1.4
        self.pierce = 0
        self.explode = 0
        self.hit_ids = set()

    def update(self, dt, player, enemies):
        self.life -= dt
        if self.life <= 0:
            self.alive = False
            return
        steps = 5
        for _ in range(steps):
            self.x += self.vx * dt / steps
            self.y += self.vy * dt / steps
            if solid(self.x, self.y):
                if self.explode:
                    explode(self.x, self.y, self.explode, self.dmg * 2.5, player, enemies)
                else:
                    burst(self.x, self.y, (200, 200, 210), 4, 100, 0.25, 2)
                self.alive = False
                return
            if self.friendly:
                for e in enemies:
                    if id(e) in self.hit_ids:
                        continue
                    if math.hypot(e.x - self.x, e.y - self.y) < e.r:
                        if self.explode:
                            explode(self.x, self.y, self.explode, self.dmg * 2.5, player, enemies)
                            self.alive = False
                            return
                        e.hit(self.dmg)
                        burst(self.x, self.y, (200, 40, 40), 6, 160, 0.35, 3)
                        self.hit_ids.add(id(e))
                        if self.pierce > 0:
                            self.pierce -= 1
                        else:
                            self.alive = False
                            return
            else:
                if math.hypot(player.x - self.x, player.y - self.y) < player.r:
                    player.damage(self.dmg)
                    burst(self.x, self.y, (200, 40, 40), 6, 160, 0.35, 3)
                    self.alive = False
                    return
                if ally is not None and ally.hp > 0 and math.hypot(ally.x - self.x, ally.y - self.y) < ally.r:
                    ally.hurt(self.dmg * 0.6)
                    burst(self.x, self.y, (200, 40, 40), 6, 160, 0.35, 3)
                    self.alive = False
                    return

    def draw(self, cx, cy):
        x, y = self.x - cx, self.y - cy
        if self.explode:
            pygame.draw.circle(screen, self.color, (int(x), int(y)), 6)
        elif not self.friendly and self.dmg <= 12:
            pygame.draw.circle(screen, self.color, (int(x), int(y)), 4)
        else:
            pygame.draw.line(screen, self.color, (x, y), (x - self.vx * 0.012, y - self.vy * 0.012), 3)


class Grenade:
    def __init__(self, x, y, a):
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(a) * 420, math.sin(a) * 420
        self.t = 1.3
        self.alive = True

    def update(self, dt, player, enemies):
        self.t -= dt
        nx, ny = self.x + self.vx * dt, self.y + self.vy * dt
        if solid(nx, self.y):
            self.vx *= -0.6
        else:
            self.x = nx
        if solid(self.x, ny):
            self.vy *= -0.6
        else:
            self.y = ny
        self.vx *= 0.97
        self.vy *= 0.97
        if self.t <= 0:
            explode(self.x, self.y, 120, 110, player, enemies)
            self.alive = False

    def draw(self, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        pygame.draw.circle(screen, (60, 100, 60), (x, y), 7)
        if int(self.t * 8) % 2 == 0:
            pygame.draw.circle(screen, (255, 80, 80), (x, y - 4), 3)


class Mine:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.arm = 1.0
        self.life = 14.0
        self.alive = True

    def update(self, dt, player, enemies):
        self.arm -= dt
        self.life -= dt
        if self.life <= 0:
            self.alive = False
            return
        if self.arm <= 0 and math.hypot(player.x - self.x, player.y - self.y) < 40:
            explode(self.x, self.y, 80, 45, player, enemies, True, False)
            self.alive = False

    def draw(self, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        pygame.draw.circle(screen, (50, 40, 55), (x, y), 10)
        if self.arm > 0:
            col = (120, 120, 120)
        else:
            col = (255, 60, 60) if int(self.life * 4) % 2 == 0 else (120, 30, 30)
        pygame.draw.circle(screen, col, (x, y), 4)


class Enemy:
    def __init__(self, kind, x, y, wave):
        s = ENEMIES[kind]
        self.kind, self.x, self.y = kind, x, y
        self.r = s["r"]
        self.maxhp = self.hp = s["hp"] * (1 + wave * 0.08)
        self.speed = s["speed"]
        self.cool = random.uniform(0.5, 1.5)
        self.angle = 0
        self.body_ang = random.uniform(0, math.tau)
        self.hitflash = 0
        self.dead_handled = False
        self.charge = 0
        self.heal_t = 1.0
        self.mine_t = 1.0
        self.is_boss = kind in BOSS_KINDS
        self.phase = "move"
        self.phase_t = 2.0
        self.dir = (1, 0)
        self.orbit = random.uniform(0, math.tau)
        self.spawn_t = 4.0
        self.ring_t = 2.0
        self.los_t = random.uniform(0, 0.15)
        self.see = False

    def sees(self, dt, player):
        self.los_t -= dt
        if self.los_t <= 0:
            self.los_t = 0.15
            self.see = has_los(self.x, self.y, player.x, player.y)
        return self.see

    def hit(self, d):
        self.hp -= d
        self.hitflash = 0.08
        snd("hit", 0.5)

    def step(self, dx, dy, dt):
        if dx or dy:
            self.body_ang = turn_toward(self.body_ang, math.atan2(dy, dx), 6 * dt)
        move_entity(self, dx * self.speed * dt, dy * self.speed * dt)

    # ---------- هوش باس‌ها ----------
    def update_boss(self, dt, player, bullets, enemies):
        global shake
        s = ENEMIES[self.kind]
        k = self.kind
        dx, dy = player.x - self.x, player.y - self.y
        dist = math.hypot(dx, dy) or 1
        ux, uy = dx / dist, dy / dist
        self.angle = math.atan2(dy, dx)
        self.hitflash -= dt
        see = self.sees(dt, player)
        enraged = self.hp < self.maxhp * 0.4
        rate_mul = 0.7 if enraged else 1.0

        if k == "gunner":
            if dist > 300:
                self.step(ux, uy, dt)
            elif dist < 200:
                self.step(-ux, -uy, dt)
            self.cool -= dt
            if self.cool <= 0 and see:
                n = 7 if enraged else 5
                spread = 0.55
                for i in range(n):
                    a = self.angle + (i / (n - 1) - 0.5) * spread * 2
                    bullets.append(Bullet(self.x, self.y, a, 380, s["dmg"], False, (255, 70, 120)))
                snd("big", 0.5)
                self.cool = 1.6 * rate_mul

        elif k == "charger":
            if self.phase == "move":
                if dist > 140:
                    self.step(ux, uy, dt)
                self.phase_t -= dt
                if self.phase_t <= 0:
                    self.phase = "wind"
                    self.phase_t = 0.9 * rate_mul
                    snd("roar", 0.7)
            elif self.phase == "wind":
                self.dir = (ux, uy)
                self.body_ang = turn_toward(self.body_ang, math.atan2(uy, ux), 10 * dt)
                self.phase_t -= dt
                if self.phase_t <= 0:
                    self.phase = "dash"
                    self.phase_t = 1.1
            elif self.phase == "dash":
                self.phase_t -= dt
                self.body_ang = math.atan2(self.dir[1], self.dir[0])
                hit_wall = move_entity(self, self.dir[0] * 620 * dt, self.dir[1] * 620 * dt)
                if dist < self.r + player.r + 6:
                    player.damage(s["dmg"])
                    burst(player.x, player.y, (200, 40, 40), 8, 200, 0.4, 4)
                    self.phase = "stun"
                    self.phase_t = 0.8
                elif hit_wall or self.phase_t <= 0:
                    shake = max(shake, 12)
                    burst(self.x, self.y, (220, 200, 160), 14, 220, 0.5, 5)
                    snd("boom", 0.6)
                    self.phase = "stun"
                    self.phase_t = 1.6
            elif self.phase == "stun":
                self.phase_t -= dt
                if self.phase_t <= 0:
                    self.phase = "move"
                    self.phase_t = 1.5 * rate_mul

        elif k == "summoner":
            if dist < 320:
                self.step(-ux, -uy, dt)
            elif dist > 480:
                self.step(ux, uy, dt)
            self.orbit += dt * 1.8
            self.ring_t -= dt
            if self.ring_t <= 0 and see:
                n = 14 if enraged else 10
                for i in range(n):
                    a = self.orbit + i * math.tau / n
                    bullets.append(Bullet(self.x, self.y, a, 260, s["dmg"], False, (190, 120, 255)))
                snd("big", 0.5)
                self.ring_t = 2.4 * rate_mul
            self.spawn_t -= dt
            if self.spawn_t <= 0:
                minions = sum(1 for e in enemies if not e.is_boss)
                if minions < 8:
                    for _ in range(2):
                        ox, oy = self.x + random.uniform(-60, 60), self.y + random.uniform(-60, 60)
                        if not blocked(ox, oy, 14):
                            enemies.append(Enemy(random.choice(["grunt", "runner"]), ox, oy, 3))
                    burst(self.x, self.y, (190, 120, 255), 14, 200, 0.5, 4)
                    snd("roar", 0.5)
                self.spawn_t = 5.0 * rate_mul

    def update(self, dt, player, bullets, enemies):
        if self.is_boss:
            self.update_boss(dt, player, bullets, enemies)
            return
        s = ENEMIES[self.kind]
        k = self.kind
        dx, dy = player.x - self.x, player.y - self.y
        dist = math.hypot(dx, dy) or 1
        ux, uy = dx / dist, dy / dist
        if not (k == "sniper" and 0 < self.charge < 0.35):
            self.angle = math.atan2(dy, dx)
        self.hitflash -= dt
        see = self.sees(dt, player)

        if k == "bomber":
            self.step(ux, uy, dt)
            if dist < self.r + player.r + 10:
                self.hp = 0
                explode(self.x, self.y, 95, s["dmg"] * 2, player, enemies)
            return

        if k == "sniper":
            self.cool -= dt
            if self.charge > 0:
                self.charge -= dt
                if self.charge <= 0:
                    bullets.append(Bullet(self.x, self.y, self.angle, 1500, s["dmg"], False, (255, 60, 60)))
                    snd("big", 0.6)
                    self.cool = 2.5
                return
            if dist < 360:
                self.step(-ux, -uy, dt)
            elif dist > 520 or not see:
                self.step(ux, uy, dt)
            if see and dist < 760 and self.cool <= 0:
                self.charge = 1.0
                snd("warn", 0.5)
            return

        if k == "healer":
            self.cool -= dt
            self.heal_t -= dt
            allies = [e for e in enemies if e is not self and e.kind != "healer" and e.hp > 0]
            if allies:
                if dist < 280:
                    self.step(-ux, -uy, dt)
                else:
                    a = min(allies, key=lambda e: (e.x - self.x) ** 2 + (e.y - self.y) ** 2)
                    ax, ay = a.x - self.x, a.y - self.y
                    ad = math.hypot(ax, ay) or 1
                    if ad > 90:
                        self.step(ax / ad, ay / ad, dt)
            else:
                self.step(ux, uy, dt)
                if dist < self.r + player.r + 4 and self.cool <= 0:
                    player.damage(s["dmg"])
                    self.cool = 0.8
            if self.heal_t <= 0:
                self.heal_t = 1.6
                healed = False
                for e in enemies:
                    if e is not self and e.hp > 0 and e.hp < e.maxhp and math.hypot(e.x - self.x, e.y - self.y) < 220:
                        e.hp = min(e.maxhp, e.hp + 18)
                        burst(e.x, e.y, (90, 230, 120), 4, 80, 0.4, 3)
                        healed = True
                if healed:
                    rings.append([self.x, self.y, 220, 0.4, 0.4, (90, 230, 120)])
                    snd("heal", 0.4)
            return

        if k == "trapper":
            self.mine_t -= dt
            if see and dist < 300:
                self.step(-ux, -uy, dt)
            elif dist > 420 or not see:
                self.step(ux, uy, dt)
            if self.mine_t <= 0 and dist < 520:
                mines.append(Mine(self.x, self.y))
                self.mine_t = 2.2
            return

        stop = 260 if s["shoot"] and see else 0
        if dist > stop:
            self.step(ux, uy, dt)
        self.cool -= dt
        if s["shoot"]:
            if self.cool <= 0 and see and dist < 560:
                a = self.angle + random.uniform(-0.1, 0.1)
                bullets.append(Bullet(self.x, self.y, a, 420, s["dmg"], False, (255, 90, 90)))
                self.cool = s["rate"] * random.uniform(0.8, 1.3)
        elif dist < self.r + player.r + 4 and self.cool <= 0:
            player.damage(s["dmg"])
            self.cool = s["rate"]
            burst(player.x, player.y, (200, 40, 40), 6, 160, 0.3, 3)

    def draw(self, cx, cy):
        s = ENEMIES[self.kind]
        k = self.kind
        x, y = int(self.x - cx), int(self.y - cy)
        if x < -80 or x > W + 80 or y < -80 or y > H + 80:
            return
        if self.charge > 0:
            ex, ey = x + math.cos(self.angle) * 900, y + math.sin(self.angle) * 900
            col = (255, 60, 60) if int(self.charge * 12) % 2 == 0 else (255, 200, 200)
            pygame.draw.line(screen, col, (x, y), (ex, ey), 2)
        if k == "charger" and self.phase == "wind":
            ex, ey = x + self.dir[0] * 500, y + self.dir[1] * 500
            pygame.draw.line(screen, (255, 80, 60), (x, y), (ex, ey), 3)
        col = (255, 255, 255) if self.hitflash > 0 else s["color"]
        if k == "charger" and self.phase == "wind" and int(self.phase_t * 14) % 2 == 0:
            col = (255, 60, 40)
        if k == "charger" and self.phase == "stun":
            col = (130, 110, 90)
        barrel = 1.9
        thick = 0.34
        if k == "sniper":
            barrel = 2.5
            thick = 0.24
        elif k == "bomber":
            barrel = 0.9
        elif k == "healer" or k == "trapper":
            barrel = 1.2
        elif k == "charger":
            barrel = 1.2
            thick = 0.5
        elif self.is_boss:
            barrel = 1.7
            thick = 0.3
        draw_tank(x, y, self.r, self.body_ang, self.angle, col, barrel, thick)
        if self.is_boss:
            pygame.draw.circle(screen, (20, 20, 20), (x, y), self.r + 4, 3)
        if k == "bomber":
            pygame.draw.circle(screen, (30, 30, 30), (x, y), max(3, self.r // 3))
        elif k == "healer":
            pygame.draw.line(screen, (255, 255, 255), (x - 6, y), (x + 6, y), 4)
            pygame.draw.line(screen, (255, 255, 255), (x, y - 6), (x, y + 6), 4)
        elif k == "trapper":
            pygame.draw.circle(screen, (40, 20, 40), (x, y), max(4, self.r // 3), 3)
        elif k == "summoner":
            for i in range(3):
                a = self.orbit * 1.5 + i * math.tau / 3
                pygame.draw.circle(screen, (230, 200, 255), (int(x + math.cos(a) * (self.r + 14)), int(y + math.sin(a) * (self.r + 14))), 5)
        if not self.is_boss:
            w = self.r * 2
            pygame.draw.rect(screen, (60, 60, 65), (x - self.r, y - self.r - 12, w, 4))
            pygame.draw.rect(screen, (90, 220, 110), (x - self.r, y - self.r - 12, w * max(self.hp, 0) / self.maxhp, 4))


class Pickup:
    def __init__(self, x, y, kind):
        self.x, self.y, self.kind, self.t = x, y, kind, 0

    def draw(self, cx, cy):
        self.t += 0.1
        x, y = int(self.x - cx), int(self.y - cy + math.sin(self.t) * 3)
        col = {"hp": (90, 230, 120), "ammo": (255, 210, 90), "gren": (120, 160, 120)}[self.kind]
        pygame.draw.circle(screen, col, (x, y), 10)
        pygame.draw.circle(screen, (255, 255, 255), (x, y), 10, 2)


# ---------- وضعیت بازی ----------
state = "menu"  # menu, play, shop, over
player = Player(sel_tank)
enemies, bullets, pickups, grenades = [], [], [], []
ally = None
ally_owned = False
wave, score = 0, 0
wave_delay = 1.5
shop_msg = ""
shop_msg_t = 0
buttons = []
MENU_BTN = pygame.Rect(W // 2 - 170, 170, 340, 90)
SND_BTN = pygame.Rect(W // 2 - 170, 272, 340, 50)
TANK_BTN = pygame.Rect(W // 2 - 170, 332, 340, 58)
auto_aim = False
last_mv = [0, 0]
auto_t = 0.0
auto_tgt = None


def new_game():
    global player, enemies, bullets, pickups, grenades, wave, score, wave_delay, grid, ally, ally_owned
    grid = make_map()
    rebuild_map_cache()
    player = Player(sel_tank)
    enemies, bullets, pickups, grenades = [], [], [], []
    ally = None
    ally_owned = False
    mines.clear()
    particles.clear()
    rings.clear()
    sticks.clear()
    wave, score, wave_delay = 0, 0, 1.5


def spawn_ally():
    global ally
    x, y = open_near(player.x, player.y)
    ally = Ally(x, y)


def spawn_wave(n):
    if n % 5 == 0:
        boss = BOSS_KINDS[(n // 5 - 1) % len(BOSS_KINDS)]
        x, y = random_open_tile((player.x, player.y), 500)
        enemies.append(Enemy(boss, x, y, n))
        for _ in range(n // 5 + 1):
            x, y = random_open_tile((player.x, player.y), 450)
            enemies.append(Enemy("grunt", x, y, n))
        return
    cnt = 3 + n * 2
    kinds = ["grunt", "runner", "tank", "bomber", "sniper", "healer", "trapper"]
    weights = [6, 3 + n // 2, max(0, n - 1), max(0, n - 2), max(0, n - 2), max(0, n - 3), max(0, n - 4)]
    for _ in range(cnt):
        kind = random.choices(kinds, weights)[0]
        x, y = random_open_tile((player.x, player.y), 450)
        enemies.append(Enemy(kind, x, y, n))


def set_msg(t):
    global shop_msg, shop_msg_t
    shop_msg, shop_msg_t = t, 2.0


def buy_weapon(name):
    p = player
    if name in p.owned:
        p.wi = p.owned.index(name)
        set_msg(f"{name} equipped")
    elif p.money >= WEAPONS[name]["price"]:
        p.money -= WEAPONS[name]["price"]
        p.owned.append(name)
        p.wi = len(p.owned) - 1
        p.mags[name] = p.mag_size(name)
        set_msg(f"Bought {name}")
        snd("pickup")
    else:
        set_msg("Not enough money")


def buy_upgrade(name):
    p = player
    u = UPGRADES[name]
    lvl = p.up[name]
    if lvl >= u["max"]:
        set_msg("Max level")
        return
    cost = u["base"] + u["step"] * lvl
    if p.money < cost:
        set_msg("Not enough money")
        return
    p.money -= cost
    p.up[name] += 1
    if name == "Health":
        p.maxhp += 20
        p.hp += 20
    set_msg(f"{name} upgraded")
    snd("pickup")


def buy_item(kind):
    global ally_owned
    p = player
    if kind == "heal":
        if p.money >= 80 and p.hp < p.maxhp:
            p.money -= 80
            p.hp = p.maxhp
            set_msg("Healed")
            snd("pickup")
        else:
            set_msg("Can't buy")
    elif kind == "gren":
        if p.money >= 60 and p.grenades < 9:
            p.money -= 60
            p.grenades = min(9, p.grenades + 2)
            set_msg("+2 grenades")
            snd("pickup")
        else:
            set_msg("Can't buy")
    elif kind == "ammo":
        if p.money >= 40:
            p.money -= 40
            p.refill()
            set_msg("Ammo refilled")
            snd("pickup")
        else:
            set_msg("Not enough money")
    elif kind == "ally":
        if ally_owned:
            set_msg("You already have an ally")
        elif p.money >= ALLY_PRICE:
            p.money -= ALLY_PRICE
            ally_owned = True
            spawn_ally()
            set_msg("Ally tank joined you!")
            snd("pickup")
        else:
            set_msg("Not enough money")


def start_next_wave():
    global state, wave, wave_delay
    state = "play"
    wave += 1
    spawn_wave(wave)
    wave_delay = 2.5
    bullets.clear()
    grenades.clear()
    mines.clear()
    sticks.clear()
    if ally_owned:
        if ally is None:
            spawn_ally()
        else:
            ally.x, ally.y = open_near(player.x, player.y)
            ally.hp = ally.maxhp
            ally.path = []
            ally.stuck = 0.0


def make_shop_buttons():
    buttons.clear()
    x0, y0 = 30, 120
    bw, bh, gap = 300, 60, 8
    for i, n in enumerate(WEAPON_NAMES):
        r = pygame.Rect(x0, y0 + i * (bh + gap), bw, bh)
        buttons.append((r, lambda n=n: buy_weapon(n), "weapon", n))
    for i, n in enumerate(UPGRADES):
        r = pygame.Rect(x0 + bw + 15, y0 + i * (bh + gap), bw, bh)
        buttons.append((r, lambda n=n: buy_upgrade(n), "upgrade", n))
    items = [("heal", "Full heal  $80"), ("gren", "+2 Grenades  $60"), ("ammo", "Refill ammo  $40"),
             ("ally", "Ally tank")]
    for i, (k, lab) in enumerate(items):
        r = pygame.Rect(x0 + (bw + 15) * 2, y0 + i * (bh + gap), bw - 15, bh)
        buttons.append((r, lambda k=k: buy_item(k), "item", lab))
    r = pygame.Rect(W - 290, H - 120, 260, 95)
    buttons.append((r, start_next_wave, "next", "Next wave >"))


def draw_button(rect, text, sub=None, enabled=True, hot=False):
    col = (70, 76, 92) if enabled else (45, 47, 55)
    if hot:
        col = (95, 105, 130)
    pygame.draw.rect(screen, col, rect, border_radius=12)
    pygame.draw.rect(screen, (150, 160, 190), rect, 3, border_radius=12)
    t = rt(F, text, (240, 240, 240) if enabled else (130, 130, 140))
    if sub:
        screen.blit(t, (rect.x + 14, rect.y + 7))
        screen.blit(rt(FS, sub, (190, 195, 210)), (rect.x + 14, rect.y + 34))
    else:
        screen.blit(t, t.get_rect(center=rect.center))


def draw_shop():
    screen.fill((24, 26, 33))
    screen.blit(rt(FM, f"SHOP  -  after wave {wave}", (255, 255, 255)), (30, 20))
    screen.blit(rt(F, f"Money: ${player.money}", (255, 220, 100)), (30, 66))
    screen.blit(rt(F, f"Grenades: {player.grenades}", (200, 220, 200)), (260, 66))
    screen.blit(rt(F, f"HP: {int(player.hp)}/{player.maxhp}", (120, 230, 140)), (480, 66))
    screen.blit(rt(FS, "WEAPONS", (160, 170, 200)), (30, 98))
    screen.blit(rt(FS, "UPGRADES", (160, 170, 200)), (345, 98))
    screen.blit(rt(FS, "ITEMS", (160, 170, 200)), (660, 98))
    mx, my = pygame.mouse.get_pos()
    for r, cb, kind, key in buttons:
        hot = r.collidepoint(mx, my)
        if kind == "weapon":
            owned = key in player.owned
            eq = owned and player.wname == key
            sub = "EQUIPPED" if eq else ("Owned - tap to equip" if owned else f"${WEAPONS[key]['price']}")
            draw_button(r, key, sub, owned or player.money >= WEAPONS[key]["price"], hot)
        elif kind == "upgrade":
            u = UPGRADES[key]
            lvl = player.up[key]
            if lvl >= u["max"]:
                sub = "MAX"
            else:
                sub = f"Lv {lvl}/{u['max']}  ${u['base'] + u['step'] * lvl}  {u['desc']}"
            draw_button(r, key, sub, lvl < u["max"] and player.money >= u["base"] + u["step"] * lvl, hot)
        elif kind == "item" and key.startswith("Ally"):
            sub = "OWNED - returns every wave" if ally_owned else f"${ALLY_PRICE}  AI teammate"
            draw_button(r, key, sub, ally_owned or player.money >= ALLY_PRICE, hot)
        else:
            draw_button(r, key, None, True, hot)
    if shop_msg_t > 0:
        t = rt(F, shop_msg, (255, 240, 150))
        screen.blit(t, (W // 2 - t.get_width() // 2, H - 45))


def draw_menu():
    screen.fill((20, 22, 30))
    t = rt(FB, "TANCKER", (240, 240, 245))
    screen.blit(t, t.get_rect(center=(W / 2, 70)))
    s = rt(F, f"Best score: {best_score}", (255, 220, 100))
    screen.blit(s, s.get_rect(center=(W / 2, 145)))
    mx, my = pygame.mouse.get_pos()
    draw_button(MENU_BTN, "START", None, True, MENU_BTN.collidepoint(mx, my))
    label = "SOUND: ON" if sound_on else "SOUND: OFF"
    if not SOUND_OK:
        label = "SOUND: N/A"
    draw_button(SND_BTN, label, None, SOUND_OK, SND_BTN.collidepoint(mx, my))
    tk = TANKS[sel_tank]
    draw_button(TANK_BTN, f"TANK: {tk['name']}  >", f"HP {tk['hp']}  SPEED {tk['speed']}  DMG x{tk['dmg']}",
                True, TANK_BTN.collidepoint(mx, my))

    # ---------- شکل تانک (به رنگ تانک انتخابی) ----------
    cx, cy = W // 2, 470
    mid = tk["col"]
    dark = tuple(int(c * 0.55) for c in mid)
    light = tuple(min(255, c + 45) for c in mid)
    pygame.draw.rect(screen, (40, 42, 46), (cx - 105, cy + 8, 210, 40), border_radius=20)
    pygame.draw.rect(screen, (90, 94, 100), (cx - 105, cy + 8, 210, 40), 3, border_radius=20)
    for i in range(5):
        wx = cx - 78 + i * 39
        pygame.draw.circle(screen, (70, 74, 80), (wx, cy + 28), 13)
        pygame.draw.circle(screen, (130, 135, 142), (wx, cy + 28), 5)
    pygame.draw.rect(screen, mid, (cx - 85, cy - 22, 170, 36), border_radius=8)
    pygame.draw.rect(screen, dark, (cx - 85, cy - 22, 170, 36), 3, border_radius=8)
    pygame.draw.rect(screen, light, (cx - 75, cy - 17, 150, 6), border_radius=3)
    pygame.draw.rect(screen, dark, (cx + 10, cy - 46, 120, 14), border_radius=4)
    pygame.draw.rect(screen, mid, (cx + 10, cy - 44, 120, 6), border_radius=3)
    pygame.draw.rect(screen, dark, (cx + 122, cy - 50, 14, 22), border_radius=3)
    pygame.draw.ellipse(screen, mid, (cx - 48, cy - 62, 96, 48))
    pygame.draw.ellipse(screen, dark, (cx - 48, cy - 62, 96, 48), 3)
    pygame.draw.circle(screen, light, (cx - 8, cy - 50), 7)
    pygame.draw.circle(screen, dark, (cx + 14, cy - 56), 8, 3)


# ---------- لمس ----------
sticks = {}
STICK_R = 90
BTN, GAP = 100, 10


def slot(col, row):
    return pygame.Rect(W - 20 - (col + 1) * BTN - col * GAP, H - 20 - (row + 1) * BTN - row * GAP, BTN, BTN)


reload_btn = slot(0, 0)
gren_btn = slot(1, 0)
dash_btn = slot(2, 0)
slow_btn = slot(3, 0)
auto_btn = slot(0, 1)
swap_btn = slot(1, 1)
shield_btn = slot(2, 1)
BUTTON_LIST = [(reload_btn, "R"), (gren_btn, "G"), (dash_btn, "DSH"), (slow_btn, "SLO"),
               (auto_btn, "AIM"), (swap_btn, "SWP"), (shield_btn, "SHD")]


def stick_vec(s):
    dx, dy = s["x"] - s["ox"], s["y"] - s["oy"]
    d = math.hypot(dx, dy)
    if d < 1:
        return 0, 0, 0
    k = min(d, STICK_R) / STICK_R
    return dx / d * k, dy / d * k, d


def click_at(fx, fy):
    global state, sel_tank
    if state == "menu":
        if MENU_BTN.collidepoint(fx, fy):
            snd("click")
            new_game()
            state = "play"
        elif SND_BTN.collidepoint(fx, fy) and SOUND_OK:
            set_sound(not sound_on)
            snd("click")
        elif TANK_BTN.collidepoint(fx, fy):
            sel_tank = (sel_tank + 1) % len(TANKS)
            save_data()
            snd("click")
    elif state == "shop":
        for r, cb, kind, key in buttons:
            if r.collidepoint(fx, fy):
                snd("click")
                cb()
                break
    elif state == "over":
        go_menu()


def draw_minimap():
    mw, mh = mini_surf.get_size()
    ox, oy = W - mw - 15, 15
    screen.blit(mini_surf, (ox, oy))
    sx, sy = mw / WORLD_W, mh / WORLD_H
    for e in enemies:
        pygame.draw.circle(screen, (255, 80, 80), (int(ox + e.x * sx), int(oy + e.y * sy)), 4 if e.is_boss else 2)
    if ally is not None:
        pygame.draw.circle(screen, (110, 240, 150), (int(ox + ally.x * sx), int(oy + ally.y * sy)), 3)
    pygame.draw.circle(screen, (90, 170, 255), (int(ox + player.x * sx), int(oy + player.y * sy)), 3)


def draw_boss_bar():
    bosses = [e for e in enemies if e.is_boss]
    if not bosses:
        return
    b = bosses[0]
    bw = 420
    x = W // 2 - bw // 2
    colors = {"gunner": (200, 50, 70), "charger": (235, 130, 40), "summoner": (150, 90, 220)}
    pygame.draw.rect(screen, (40, 40, 45), (x - 3, 17, bw + 6, 24), border_radius=6)
    pygame.draw.rect(screen, colors[b.kind], (x, 20, bw * max(b.hp, 0) / b.maxhp, 18), border_radius=5)
    t = rt(FS, b.kind.upper() + " BOSS", (245, 245, 245))
    screen.blit(t, t.get_rect(center=(W // 2, 29)))


def draw_touch_buttons():
    p = player
    info = {
        "DSH": (p.dash_cd, p.dash_t > 0),
        "SHD": (p.shield_cd, p.shield_t > 0),
        "SLO": (p.slow_cd, p.slow_t > 0),
        "AIM": (0, auto_aim),
    }
    for rect, label in BUTTON_LIST:
        cd, active = info.get(label, (0, False))
        if active:
            pygame.draw.ellipse(screen, (60, 160, 90), rect)
        ring = (200, 200, 210) if (cd <= 0 or active) else (90, 90, 100)
        pygame.draw.ellipse(screen, ring, rect, 4)
        if cd > 0 and not active:
            label_txt = str(math.ceil(cd))
            tcol = (130, 130, 140)
        else:
            label_txt = label
            tcol = (230, 230, 230)
        t = rt(F, label_txt, tcol)
        screen.blit(t, t.get_rect(center=rect.center))


def find_target():
    best, bd = None, 99999
    for en in enemies:
        if en.hp <= 0:
            continue
        d = math.hypot(en.x - player.x, en.y - player.y)
        if d < bd and d < 650 and has_los(player.x, player.y, en.x, en.y):
            best, bd = en, d
    return best


make_shop_buttons()

# ---------- حلقه اصلی ----------
while True:
    dt = min(clock.tick(60) / 1000, 0.05)
    if shop_msg_t > 0:
        shop_msg_t -= dt

    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            pygame.quit(); sys.exit()
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                pygame.quit(); sys.exit()
            if e.key == pygame.K_m and SOUND_OK:
                set_sound(not sound_on)
            if state == "play":
                if e.key == pygame.K_r: player.reload()
                if e.key in (pygame.K_q, pygame.K_TAB): player.swap()
                if e.key == pygame.K_g: player.throw_grenade(grenades)
                if e.key == pygame.K_t: auto_aim = not auto_aim
                if e.key == pygame.K_SPACE: player.use_dash(last_mv)
                if e.key == pygame.K_e: player.use_shield()
                if e.key == pygame.K_f: player.use_slow()
                if pygame.K_1 <= e.key <= pygame.K_5: player.select(e.key - pygame.K_1)
            if e.key == pygame.K_RETURN:
                if state == "menu":
                    new_game(); state = "play"
                elif state == "shop":
                    start_next_wave()
                elif state == "over":
                    go_menu()
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            click_at(*e.pos)
        if e.type == pygame.MOUSEWHEEL and state == "play":
            player.swap(-e.y)
        if e.type == pygame.FINGERDOWN:
            fx, fy = e.x * W, e.y * H
            if state != "play":
                click_at(fx, fy)
            elif reload_btn.collidepoint(fx, fy):
                player.reload()
            elif gren_btn.collidepoint(fx, fy):
                player.throw_grenade(grenades)
            elif dash_btn.collidepoint(fx, fy):
                player.use_dash(last_mv)
            elif slow_btn.collidepoint(fx, fy):
                player.use_slow()
            elif shield_btn.collidepoint(fx, fy):
                player.use_shield()
            elif auto_btn.collidepoint(fx, fy):
                auto_aim = not auto_aim
            elif swap_btn.collidepoint(fx, fy):
                player.swap()
            else:
                role = "move" if fx < W / 2 else "aim"
                if not any(s["role"] == role for s in sticks.values()):
                    sticks[e.finger_id] = dict(role=role, ox=fx, oy=fy, x=fx, y=fy)
        if e.type == pygame.FINGERMOTION and e.finger_id in sticks:
            sticks[e.finger_id]["x"], sticks[e.finger_id]["y"] = e.x * W, e.y * H
        if e.type == pygame.FINGERUP:
            sticks.pop(e.finger_id, None)

    cam_x = min(max(player.x - W / 2, 0), WORLD_W - W)
    cam_y = min(max(player.y - H / 2, 0), WORLD_H - H)

    if state == "play":
        keys = pygame.key.get_pressed()
        mv = [keys[pygame.K_d] - keys[pygame.K_a], keys[pygame.K_s] - keys[pygame.K_w]]
        firing = False
        manual_aim = False

        auto_t -= dt
        if auto_aim and auto_t <= 0:
            auto_t = 0.12
            auto_tgt = find_target()
        valid = auto_aim and auto_tgt is not None and auto_tgt.hp > 0

        for s in sticks.values():
            vx, vy, d = stick_vec(s)
            if s["role"] == "move":
                mv = [vx, vy]
            else:
                manual_aim = True
                if d > 12:
                    player.angle = math.atan2(vy, vx)
                firing = True
        if valid and not manual_aim:
            player.angle = math.atan2(auto_tgt.y - player.y, auto_tgt.x - player.x)
            firing = True
        if pygame.mouse.get_focused() and not sticks:
            mx, my = pygame.mouse.get_pos()
            if not valid:
                player.angle = math.atan2(my + cam_y - player.y, mx + cam_x - player.x)
            if pygame.mouse.get_pressed()[0]:
                firing = True
            if valid:
                player.angle = math.atan2(auto_tgt.y - player.y, auto_tgt.x - player.x)
                firing = True
        last_mv = list(mv)

        wdt = dt * (0.4 if player.slow_t > 0 else 1.0)

        player.update(dt, mv)
        if firing:
            player.shoot(bullets)

        if ally is not None:
            ally.update(dt, player, enemies, bullets)
            if ally.hp <= 0:
                burst(ally.x, ally.y, (90, 205, 125), 16, 240, 0.6, 5)
                snd("boom", 0.5)
                ally = None

        for en in list(enemies):
            en.update(wdt, player, bullets, enemies)
        for b in bullets:
            b.update(wdt, player, enemies)
        for g in grenades:
            g.update(wdt, player, enemies)
        for m in mines:
            m.update(wdt, player, enemies)
        bullets = [b for b in bullets if b.alive]
        grenades = [g for g in grenades if g.alive]
        mines[:] = [m for m in mines if m.alive]

        for en in enemies:
            if en.hp <= 0 and not en.dead_handled:
                en.dead_handled = True
                s = ENEMIES[en.kind]
                score += s["score"]
                player.money += s["money"]
                burst(en.x, en.y, s["color"], 16, 240, 0.6, 5)
                if en.is_boss:
                    snd("boom", 0.9)
                if random.random() < (1.0 if en.is_boss else 0.25):
                    pickups.append(Pickup(en.x, en.y, random.choice(["hp", "ammo", "gren"])))
        enemies = [en for en in enemies if en.hp > 0]

        for p in pickups[:]:
            if math.hypot(p.x - player.x, p.y - player.y) < 26:
                if p.kind == "hp":
                    player.hp = min(player.maxhp, player.hp + 25)
                elif p.kind == "ammo":
                    player.refill()
                else:
                    player.grenades = min(9, player.grenades + 1)
                pickups.remove(p)
                snd("pickup")

        if not enemies:
            wave_delay -= dt
            if wave_delay <= 0:
                if wave > 0:
                    state = "shop"
                    bullets.clear()
                    grenades.clear()
                    mines.clear()
                    sticks.clear()
                    player.hp = min(player.maxhp, player.hp + 20)
                    if ally is not None:
                        ally.hp = ally.maxhp
                    make_shop_buttons()
                else:
                    wave += 1
                    spawn_wave(wave)
                    wave_delay = 2.5

        if player.hp <= 0:
            state = "over"
            sticks.clear()
            play_lose_song()
            if score > best_score:
                best_score = score
            save_data()

        update_particles(dt)
        shake *= 0.85

    # ---------- رسم ----------
    if state == "menu":
        draw_menu()
    elif state == "shop":
        draw_shop()
    else:
        sx, sy = random.uniform(-shake, shake), random.uniform(-shake, shake)
        cx = int(min(max(cam_x + sx, 0), WORLD_W - W))
        cy = int(min(max(cam_y + sy, 0), WORLD_H - H))
        screen.blit(map_surf, (0, 0), (cx, cy, W, H))

        for p in pickups:
            p.draw(cx, cy)
        for m in mines:
            m.draw(cx, cy)
        for g in grenades:
            g.draw(cx, cy)
        for en in enemies:
            en.draw(cx, cy)
        if ally is not None:
            ally.draw(cx, cy)
        player.draw(cx, cy)
        for b in bullets:
            b.draw(cx, cy)
        for p in particles:
            k = p[4] / p[5]
            pygame.draw.circle(screen, p[6], (int(p[0] - cx), int(p[1] - cy)), max(1, int(p[7] * k)))
        for r in rings:
            k = r[3] / r[4]
            rcol = r[5] if len(r) > 5 else (255, 200, 100)
            pygame.draw.circle(screen, rcol, (int(r[0] - cx), int(r[1] - cy)), max(1, int(r[2] * (1 - k * 0.5))), 3)

        if player.slow_t > 0:
            screen.blit(slow_overlay, (0, 0))

        pygame.draw.rect(screen, (50, 50, 55), (20, 20, 240, 22), border_radius=6)
        pygame.draw.rect(screen, (90, 220, 110), (20, 20, 240 * max(player.hp, 0) / player.maxhp, 22), border_radius=6)
        ammo = "RELOADING" if player.reload_t > 0 else f"{player.mags[player.wname]}/{player.mag_size()}"
        screen.blit(rt(F, f"{player.wname}  {ammo}", (240, 240, 240)), (20, 50))
        screen.blit(rt(F, f"Wave {wave}   Score {score}   $ {player.money}", (240, 240, 240)), (20, 80))
        screen.blit(rt(F, f"Grenades {player.grenades}", (200, 220, 200)), (20, 110))
        screen.blit(rt(F, "AUTO-AIM ON" if auto_aim else "AUTO-AIM OFF",
                       (120, 230, 140) if auto_aim else (170, 170, 180)), (20, 140))
        if ally is not None:
            screen.blit(rt(F, f"ALLY  {int(ally.hp)}/{ally.maxhp}", (120, 240, 160)), (20, 170))
        elif ally_owned:
            screen.blit(rt(F, "ALLY: back next wave", (200, 170, 120)), (20, 170))
        draw_minimap()
        draw_boss_bar()
        draw_touch_buttons()

        for s in sticks.values():
            pygame.draw.circle(screen, (200, 200, 210), (int(s["ox"]), int(s["oy"])), STICK_R, 4)
            vx, vy, _ = stick_vec(s)
            pygame.draw.circle(screen, (235, 235, 240), (int(s["ox"] + vx * STICK_R), int(s["oy"] + vy * STICK_R)), 36)

        if not enemies and state == "play":
            t = rt(FB, f"Wave {wave + 1}", (255, 255, 255))
            screen.blit(t, t.get_rect(center=(W / 2, H / 3)))
        if state == "over":
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 150))
            screen.blit(ov, (0, 0))
            t = rt(FB, "GAME OVER", (230, 70, 70))
            screen.blit(t, t.get_rect(center=(W / 2, H / 2 - 40)))
            t2 = rt(F, f"Score {score}   Best {best_score}   -   Tap / Enter for menu", (240, 240, 240))
            screen.blit(t2, t2.get_rect(center=(W / 2, H / 2 + 25)))

    pygame.display.flip()