# -*- coding: utf-8 -*-
"""
FORSAKEN 3D v3.0 — pygame raycasting, открытая карта, магазин, инвентарь, ростер.
F11 — Fullscreen | V — 1/3 лицо | Space — прыжок (инерция сохраняется) | 1..3 — предметы
"""
import pygame, math, random, sys, json, os
from collections import deque

W, H = 1180, 720
PLANE_BASE = 0.66
SHADES = 12
PUZZLES_PER_GEN = 4
SAVE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "forsaken_save.json")

pygame.init()
try: pygame.mixer.quit()
except Exception: pass
screen = pygame.display.set_mode((W, H), pygame.SCALED | pygame.DOUBLEBUF)
pygame.display.set_caption("FORSAKEN 3D v3.0")
clock = pygame.time.Clock()

def font(s, b=True):
    try: return pygame.font.SysFont("consolas", s, bold=b)
    except: return pygame.font.Font(None, s)
F11_, F13, F15, F17, F20, F24, F30, F44 = (font(11), font(13), font(15), font(17),
                                           font(20), font(24), font(30), font(44))

def rr(surf, col, rect, rad=8, wid=0):
    pygame.draw.rect(surf, col, rect, wid, border_radius=rad)

def txt(surf, s, f, col, x, y, center=False, shadow=True):
    t = f.render(s, True, col)
    p = (x - t.get_width()//2, y) if center else (x, y)
    if shadow:
        ts = f.render(s, True, (0, 0, 0))
        surf.blit(ts, (p[0]+1, p[1]+1))
    surf.blit(t, p)
    return t.get_width()

# ============================================================ МИР
MW = MH = 72
GRID = None
DECOR = []            # (x, y, kind)
DGRID = {}            # (cx,cy) -> [(x,y,r)]
BUILDINGS = []

DECOR_KINDS = {   # kind: (высота спрайта в клетках, радиус коллизии)
 'tree':   (2.45, 0.34), 'pine': (2.9, 0.34), 'rock': (0.75, 0.40),
 'bush':   (0.62, 0.0),  'crate': (0.8, 0.36), 'barrel': (0.9, 0.30),
 'lamp':   (2.2, 0.18),  'tent': (1.4, 0.55),  'grave': (0.85, 0.28),
 'hay':    (0.9, 0.42),  'grass': (0.34, 0.0), 'flower': (0.3, 0.0),
 'car':    (1.15, 0.62), 'fencep': (1.1, 0.22),
}

def is_wall(cx, cy):
    if 0 <= cx < MW and 0 <= cy < MH: return GRID[cy][cx] == '#'
    return True

def blocked(x, y, r=0.28, decor=True):
    for ox, oy in ((r, r), (-r, r), (r, -r), (-r, -r)):
        if is_wall(int(x+ox), int(y+oy)): return True
    if decor:
        cx, cy = int(x), int(y)
        for gx in (cx-1, cx, cx+1):
            for gy in (cy-1, cy, cy+1):
                for (dx, dy, dr) in DGRID.get((gx, gy), ()):
                    if (x-dx)**2 + (y-dy)**2 < (dr+r*0.8)**2: return True
    return False

def los(x1, y1, x2, y2):
    dx, dy = x2-x1, y2-y1
    d = math.hypot(dx, dy)
    if d < 0.01: return True
    n = int(d*4)+1
    for i in range(1, n):
        t = i/n
        if is_wall(int(x1+dx*t), int(y1+dy*t)): return False
    return True

def gen_world(seed):
    global GRID, DECOR, DGRID, BUILDINGS
    rnd = random.Random(seed)
    GRID = [['.']*MW for _ in range(MH)]
    for i in range(MW):
        GRID[0][i] = GRID[MH-1][i] = '#'
    for j in range(MH):
        GRID[j][0] = GRID[j][MW-1] = '#'
    BUILDINGS = []
    tries = 0
    while len(BUILDINGS) < 15 and tries < 400:
        tries += 1
        w, h = rnd.randint(6, 13), rnd.randint(5, 11)
        x, y = rnd.randint(4, MW-w-5), rnd.randint(4, MH-h-5)
        nr = pygame.Rect(x-3, y-3, w+6, h+6)
        if any(nr.colliderect(b) for b in BUILDINGS): continue
        b = pygame.Rect(x, y, w, h); BUILDINGS.append(b)
        for i in range(x, x+w): GRID[y][i] = GRID[y+h-1][i] = '#'
        for j in range(y, y+h): GRID[j][x] = GRID[j][x+w-1] = '#'
        for _ in range(rnd.randint(2, 3)):
            s = rnd.randint(0, 3)
            if s == 0: GRID[y][rnd.randint(x+1, x+w-2)] = '.'
            elif s == 1: GRID[y+h-1][rnd.randint(x+1, x+w-2)] = '.'
            elif s == 2: GRID[rnd.randint(y+1, y+h-2)][x] = '.'
            else: GRID[rnd.randint(y+1, y+h-2)][x+w-1] = '.'
        if w > 9 and h > 7 and rnd.random() < 0.6:            # внутренняя перегородка
            mx = x + w//2
            for j in range(y+1, y+h-1): GRID[j][mx] = '#'
            GRID[rnd.randint(y+1, y+h-2)][mx] = '.'
    for _ in range(26):                                       # обломки стен в поле
        x, y = rnd.randint(3, MW-12), rnd.randint(3, MH-12)
        L = rnd.randint(3, 8)
        if rnd.random() < .5:
            for i in range(L): GRID[y][x+i] = '#'
        else:
            for i in range(L): GRID[y+i][x] = '#'

    DECOR = []; DGRID = {}
    def put(x, y, k):
        r = DECOR_KINDS[k][1]
        if blocked(x, y, 0.35, decor=True) or is_wall(int(x), int(y)): return
        DECOR.append((x, y, k))
        if r > 0:
            DGRID.setdefault((int(x), int(y)), []).append((x, y, r))
    free = [(x, y) for y in range(2, MH-2) for x in range(2, MW-2) if not is_wall(x, y)]
    rnd.shuffle(free)
    plan = ([('tree', 190), ('pine', 90), ('bush', 130), ('rock', 70), ('grass', 420),
             ('flower', 150), ('crate', 45), ('barrel', 40), ('lamp', 34), ('tent', 16),
             ('grave', 26), ('hay', 30), ('car', 12)])
    idx = 0
    for kind, n in plan:
        for _ in range(n):
            if idx >= len(free): break
            cx, cy = free[idx % len(free)]; idx += 1
            put(cx + rnd.random()*0.8+0.1, cy + rnd.random()*0.8+0.1, kind)
    for b in BUILDINGS:                                       # заборчики вокруг зданий
        for i in range(b.left-2, b.right+2, 2):
            put(i+0.5, b.top-2.5, 'fencep'); put(i+0.5, b.bottom+1.5, 'fencep')

# ============================================================ ТЕКСТУРЫ
def noise(s, n, a=18):
    for _ in range(n):
        x, y = random.randrange(64), random.randrange(64)
        c = s.get_at((x, y)); k = random.randint(-a, a)
        s.set_at((x, y), (max(0, min(255, c[0]+k)), max(0, min(255, c[1]+k)), max(0, min(255, c[2]+k))))

def t_brick():
    s = pygame.Surface((64, 64)); s.fill((58, 48, 44))
    for r in range(8):
        o = 8 if r % 2 else 0
        for c in range(5): pygame.draw.rect(s, (116, 82, 68), (((c*16+o) % 64)+1, r*8+1, 14, 6))
    noise(s, 900, 22); return s
def t_wood():
    s = pygame.Surface((64, 64)); s.fill((92, 64, 40))
    for i in range(0, 64, 8):
        pygame.draw.line(s, (66, 44, 28), (0, i), (63, i))
        pygame.draw.line(s, (118, 84, 52), (0, i+3), (63, i+3))
    for _ in range(40):
        x, y = random.randrange(64), random.randrange(64)
        pygame.draw.line(s, (74, 50, 32), (x, y), (x+random.randint(3, 9), y))
    noise(s, 500, 14); return s
def t_concrete():
    s = pygame.Surface((64, 64)); s.fill((78, 80, 84))
    for i in range(0, 64, 16):
        pygame.draw.line(s, (58, 60, 64), (0, i), (63, i)); pygame.draw.line(s, (92, 94, 98), (i, 0), (i, 63))
    for _ in range(14):
        x, y = random.randrange(58), random.randrange(56)
        pygame.draw.rect(s, (64, 66, 70), (x, y, random.randint(2, 7), random.randint(2, 6)))
    noise(s, 1100, 16); return s
def t_metal():
    s = pygame.Surface((64, 64)); s.fill((70, 74, 82))
    for i in range(0, 64, 10): pygame.draw.line(s, (54, 58, 66), (i, 0), (i, 63), 3)
    for y in (6, 57):
        for x in range(6, 64, 12): pygame.draw.circle(s, (120, 126, 138), (x, y), 2)
    noise(s, 700, 18); return s

def shade_cols(t, night):
    out = []
    for s in range(SHADES):
        f = 1.0 - (0.94 if night else 0.86)*(s/(SHADES-1))
        sh = t.copy(); v = int(255*f)
        sh.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
        out.append([sh.subsurface((i, 0, 1, 64)).copy() for i in range(64)])
    return out

RAW_TEX = [t_brick(), t_wood(), t_concrete(), t_metal()]
TEXSETS = {0: [shade_cols(t, False) for t in RAW_TEX], 1: [shade_cols(t, True) for t in RAW_TEX]}
def tex_for(cx, cy): return (cx*5 + cy*11 + (cx*cy) % 3) % 4

# ============================================================ СПРАЙТЫ
def shade_set(surf, night=False):
    out = []
    for s in range(SHADES):
        f = 1.0 - (0.90 if night else 0.82)*(s/(SHADES-1))
        c = surf.copy(); v = int(255*f)
        c.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT); out.append(c)
    return out

def box(s, c, r): pygame.draw.rect(s, c, r); pygame.draw.rect(s, (12, 10, 12), r, 1)

def char_frames(pal, style="none", downed=False):
    skin, shirt, pants = pal
    fr = []
    for f in range(4):
        sw = [0, 5, 0, -5][f]
        s = pygame.Surface((48, 78), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 70), (10, 70, 28, 8))
        box(s, pants, (14+sw//2, 46, 9, 26)); box(s, pants, (25-sw//2, 46, 9, 26))
        box(s, shirt, (14, 18, 20, 28))
        box(s, skin, (5, 18-sw//2, 9, 26)); box(s, skin, (34, 18+sw//2, 9, 26))
        box(s, skin, (15, 1, 18, 16))
        pygame.draw.rect(s, (25, 20, 20), (19, 6, 3, 3)); pygame.draw.rect(s, (25, 20, 20), (26, 6, 3, 3))
        pygame.draw.rect(s, (25, 20, 20), (21, 12, 6, 2))
        if style == "hockey":                       # Jason
            pygame.draw.rect(s, (225, 225, 215), (14, 2, 20, 15))
            for p in ((19, 7), (26, 7), (22, 12)): pygame.draw.rect(s, (40, 30, 30), (p[0], p[1], 3, 3))
            pygame.draw.polygon(s, (200, 205, 215), [(43, 20+sw//2), (48, 2+sw//2), (44, 26+sw//2)])
            pygame.draw.rect(s, (60, 50, 45), (41, 26+sw//2, 5, 7))
        elif style == "hood":                       # 007n7
            pygame.draw.rect(s, (28, 30, 36), (12, -1, 24, 13))
            pygame.draw.rect(s, (255, 60, 60), (19, 8, 3, 3)); pygame.draw.rect(s, (255, 60, 60), (26, 8, 3, 3))
        elif style == "glitch":                     # John Doe / 1x1x1x1
            for _ in range(9):
                y = random.randrange(0, 70)
                pygame.draw.rect(s, (0, 255, 200), (random.randrange(6, 36), y, random.randrange(3, 12), 2))
            pygame.draw.rect(s, (255, 255, 255), (18, 6, 4, 4)); pygame.draw.rect(s, (255, 255, 255), (26, 6, 4, 4))
        elif style == "clown":                      # c00lkidd
            pygame.draw.rect(s, (220, 40, 40), (15, 1, 18, 16))
            pygame.draw.rect(s, (0, 0, 0), (18, 6, 4, 4)); pygame.draw.rect(s, (0, 0, 0), (26, 6, 4, 4))
            pygame.draw.rect(s, (0, 0, 0), (19, 12, 10, 2))
        elif style == "cape":
            pygame.draw.polygon(s, (200, 40, 60), [(13, 18), (35, 18), (40, 50), (8, 50)])
            box(s, shirt, (14, 18, 20, 28))
        elif style == "helmet":
            pygame.draw.rect(s, (240, 190, 60), (13, 0, 22, 8))
        elif style == "sword":
            pygame.draw.polygon(s, (210, 215, 225), [(43, 22+sw//2), (46, 0+sw//2), (41, 24+sw//2)])
        if downed: s = pygame.transform.rotate(s, 82)
        fr.append(s)
    return fr

def spr_gen(stage):
    s = pygame.Surface((58, 66), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (0, 0, 0, 80), (8, 58, 42, 8))
    box(s, (72, 74, 80), (8, 20, 42, 38)); box(s, (94, 96, 102), (12, 12, 34, 12))
    pygame.draw.rect(s, (42, 44, 48), (14, 26, 30, 14))
    for i in range(4): pygame.draw.line(s, (124, 124, 132), (17+i*7, 26), (17+i*7, 40))
    box(s, (88, 72, 46), (2, 28, 7, 20)); box(s, (88, 72, 46), (49, 28, 7, 20))
    for i in range(PUZZLES_PER_GEN):
        c = (60, 255, 110) if i < stage else (255, 70, 60)
        pygame.draw.rect(s, c, (14+i*8, 46, 6, 6)); pygame.draw.rect(s, (15, 15, 15), (14+i*8, 46, 6, 6), 1)
    return s

def spr_door(on):
    s = pygame.Surface((90, 110), pygame.SRCALPHA)
    box(s, (60, 60, 66), (0, 0, 90, 110)); box(s, (36, 92, 50) if on else (74, 42, 42), (9, 9, 72, 101))
    for i in range(5): pygame.draw.line(s, (20, 20, 24), (9, 18+i*20), (80, 18+i*20))
    lc = (70, 255, 120) if on else (255, 60, 60)
    pygame.draw.circle(s, lc, (45, 16), 6)
    t = F17.render("EXIT", True, lc); s.blit(t, (45-t.get_width()//2, 46))
    return s

def spr_decor(k):
    if k in ('tree', 'pine'):
        s = pygame.Surface((70, 110), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 60), (22, 100, 26, 9))
        pygame.draw.rect(s, (78, 54, 32), (30, 58, 10, 46)); pygame.draw.rect(s, (52, 36, 22), (30, 58, 10, 46), 1)
        if k == 'tree':
            for cx, cy, r, c in ((35, 40, 26, (40, 92, 48)), (22, 52, 18, (34, 80, 42)),
                                 (48, 52, 18, (46, 104, 54)), (35, 26, 18, (52, 116, 60))):
                pygame.draw.circle(s, c, (cx, cy), r)
        else:
            for i, wdt in enumerate((32, 26, 20, 13)):
                y = 74 - i*17
                pygame.draw.polygon(s, (30+i*6, 78+i*8, 44+i*4),
                                    [(35-wdt, y), (35+wdt, y), (35, y-26)])
        return s
    if k == 'bush':
        s = pygame.Surface((44, 30), pygame.SRCALPHA)
        for cx, cy, r in ((14, 18, 12), (28, 17, 12), (21, 12, 12)):
            pygame.draw.circle(s, (44, 96, 50), (cx, cy), r)
        return s
    if k == 'rock':
        s = pygame.Surface((46, 34), pygame.SRCALPHA)
        pygame.draw.polygon(s, (110, 112, 118), [(4, 32), (12, 10), (28, 4), (42, 16), (40, 32)])
        pygame.draw.polygon(s, (78, 80, 86), [(4, 32), (12, 10), (28, 4), (42, 16), (40, 32)], 2)
        return s
    if k == 'crate':
        s = pygame.Surface((40, 40), pygame.SRCALPHA)
        box(s, (140, 100, 56), (2, 2, 36, 36))
        pygame.draw.line(s, (96, 68, 36), (2, 2), (37, 37), 3); pygame.draw.line(s, (96, 68, 36), (37, 2), (2, 37), 3)
        return s
    if k == 'barrel':
        s = pygame.Surface((32, 44), pygame.SRCALPHA)
        box(s, (150, 60, 50), (2, 4, 28, 38))
        for y in (12, 24, 34): pygame.draw.line(s, (60, 60, 66), (2, y), (29, y), 3)
        return s
    if k == 'lamp':
        s = pygame.Surface((26, 96), pygame.SRCALPHA)
        pygame.draw.rect(s, (60, 62, 70), (10, 16, 6, 78))
        pygame.draw.rect(s, (52, 54, 62), (2, 6, 22, 12))
        pygame.draw.rect(s, (255, 236, 160), (5, 12, 16, 6))
        return s
    if k == 'tent':
        s = pygame.Surface((70, 50), pygame.SRCALPHA)
        pygame.draw.polygon(s, (60, 110, 90), [(4, 48), (35, 4), (66, 48)])
        pygame.draw.polygon(s, (30, 60, 50), [(24, 48), (35, 18), (46, 48)])
        return s
    if k == 'grave':
        s = pygame.Surface((34, 40), pygame.SRCALPHA)
        pygame.draw.rect(s, (128, 130, 136), (6, 10, 22, 30))
        pygame.draw.circle(s, (128, 130, 136), (17, 11), 11)
        pygame.draw.rect(s, (90, 92, 98), (14, 16, 6, 16)); pygame.draw.rect(s, (90, 92, 98), (10, 20, 14, 5))
        return s
    if k == 'hay':
        s = pygame.Surface((46, 38), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (196, 170, 84), (2, 4, 42, 32))
        for i in range(7): pygame.draw.arc(s, (150, 128, 60), (2+i, 4, 42-2*i, 32), 0.6, 2.6, 1)
        return s
    if k == 'car':
        s = pygame.Surface((80, 42), pygame.SRCALPHA)
        box(s, (120, 50, 45), (2, 14, 76, 20)); box(s, (110, 116, 128), (18, 2, 40, 14))
        pygame.draw.circle(s, (25, 25, 28), (18, 36), 7); pygame.draw.circle(s, (25, 25, 28), (62, 36), 7)
        return s
    if k == 'fencep':
        s = pygame.Surface((16, 44), pygame.SRCALPHA)
        box(s, (108, 78, 48), (4, 2, 8, 40)); pygame.draw.rect(s, (128, 96, 60), (0, 12, 16, 4))
        return s
    if k == 'grass':
        s = pygame.Surface((22, 16), pygame.SRCALPHA)
        for i in range(5):
            x = 2+i*4
            pygame.draw.line(s, (58+random.randint(0, 30), 120, 50), (x, 15), (x+random.randint(-3, 3), 2), 2)
        return s
    s = pygame.Surface((16, 14), pygame.SRCALPHA)             # flower
    pygame.draw.line(s, (60, 130, 60), (8, 13), (8, 6), 2)
    pygame.draw.circle(s, random.choice([(240, 90, 110), (250, 220, 90), (200, 140, 240)]), (8, 5), 4)
    return s

DECOR_SPR = {}
def build_sprites(night):
    global KILLER_SPR, GEN_SPR, DOOR_SPR, DECOR_SPR, BOT_SPR
    DECOR_SPR = {k: shade_set(spr_decor(k), night) for k in DECOR_KINDS}
    GEN_SPR = [shade_set(spr_gen(i), night) for i in range(PUZZLES_PER_GEN+1)]
    DOOR_SPR = [shade_set(spr_door(False), night), shade_set(spr_door(True), night)]

BOT_PAL = [((255, 204, 102), (80, 140, 220), (40, 50, 70)), ((240, 180, 150), (200, 80, 90), (60, 55, 50)),
           ((210, 200, 190), (120, 200, 120), (50, 60, 50)), ((190, 160, 210), (230, 160, 60), (45, 45, 55)),
           ((250, 220, 160), (90, 90, 200), (40, 40, 60))]

# ============================================================ РОСТЕР
AB = {
 'heal':   dict(n="Первая помощь", cd=26, d="+45 HP себе или упавшему рядом"),
 'sprint': dict(n="Ускорение",     cd=18, d="7с +40% скорости и бесконечная стамина"),
 'sword':  dict(n="Клинок Гостя",  cd=30, d="Отбрасывает и оглушает убийцу на 2.5с"),
 'rally':  dict(n="Боевой клич",   cd=34, d="Все выжившие рядом получают ускорение"),
 'weld':   dict(n="Ремкомплект",   cd=32, d="Мгновенно решает один пазл генератора"),
 'wall':   dict(n="Барьер",        cd=28, d="Ставит стену, блокирующую убийцу на 12с"),
 'blinkd': dict(n="Теневой рывок", cd=14, d="Быстрый рывок вперёд сквозь опасность"),
 'clone':  dict(n="Обманка",       cd=30, d="Клон уводит убийцу в другую сторону"),
 'push':   dict(n="Линкед-удар",   cd=26, d="Мощный толчок: убийца отлетает и тормозит"),
 'dash':   dict(n="Рампа",         cd=12, d="Разгон на скейте вперёд"),
 'smoke':  dict(n="Дым",           cd=28, d="6с невидимость, сбрасывает погоню"),
 'invis':  dict(n="Маскировка",    cd=30, d="5с полная невидимость и тишина"),
 'scan':   dict(n="Сканер",        cd=24, d="10с генераторы и убийца видны сквозь стены"),
 'dice':   dict(n="Кубик судьбы",  cd=20, d="Случайный бонус: хил / скорость / щит / монеты"),
 'jack':   dict(n="Джекпот",       cd=40, d="+35 HP, +60 монет к награде"),
 'ward':   dict(n="Барьер света",  cd=30, d="Щит: блокирует следующий удар"),
 'bless':  dict(n="Благословение", cd=34, d="Лечит себя и всех выживших рядом"),
 'sense':  dict(n="Чутьё",         cd=15, d="4с чувствуешь убийцу сквозь стены"),
}
SURV = [
 dict(id='noob', name="NOOB", cost=0, col=((255, 204, 102), (80, 140, 220), (40, 50, 70)), style="none", hp=100,
      spd=1.00, passive="Новичок: пазлы на 1 линию проще, +15% скорость взлома", ab=['heal', 'sprint']),
 dict(id='guest', name="GUEST 1337", cost=0, col=((240, 200, 160), (60, 70, 90), (40, 42, 52)), style="sword", hp=110,
      spd=0.98, passive="Ветеран: первый удар за матч наносит вдвое меньше урона", ab=['sword', 'rally']),
 dict(id='builder', name="BUILDERMAN", cost=600, col=((240, 190, 150), (230, 170, 60), (60, 60, 70)), style="helmet",
      hp=105, spd=0.96, passive="Инженер: +8с на таймер пазла, генераторы видны на карте", ab=['weld', 'wall']),
 dict(id='twotime', name="TWO TIME", cost=900, col=((235, 180, 190), (70, 40, 80), (35, 35, 45)), style="none", hp=90,
      spd=1.06, passive="Второй шанс: один раз за матч поднимается с 35 HP", ab=['blinkd', 'clone']),
 dict(id='shed', name="SHEDLETSKY", cost=850, col=((245, 205, 160), (60, 90, 200), (45, 45, 55)), style="sword", hp=125,
      spd=0.99, passive="Легенда: +25 HP, видит убийцу в радиусе 12", ab=['push', 'sense']),
 dict(id='elliot', name="ELLIOT", cost=700, col=((225, 175, 140), (200, 90, 60), (50, 50, 62)), style="cape", hp=95,
      spd=1.09, passive="Скейтер: чем дольше бежишь — тем быстрее (до +25%)", ab=['dash', 'smoke']),
 dict(id='taph', name="TAPH", cost=750, col=((215, 205, 205), (55, 58, 70), (35, 35, 42)), style="hood", hp=90,
      spd=1.03, passive="Тень: убийца замечает на 40% меньшей дистанции", ab=['invis', 'scan']),
 dict(id='chance', name="CHANCE", cost=800, col=((250, 210, 170), (30, 130, 90), (40, 40, 48)), style="none", hp=100,
      spd=1.01, passive="Удача: 25% шанс полностью избежать удара, +25% монет", ab=['dice', 'jack']),
 dict(id='dusek', name="DUSEKKAR", cost=1000, col=((250, 230, 200), (120, 90, 190), (60, 55, 80)), style="cape", hp=115,
      spd=0.97, passive="Свет: медленно лечит себя и ботов рядом", ab=['ward', 'bless']),
]
KILLERS = [
 dict(id='jason', name="JASON", cost=0, col=((190, 200, 180), (40, 60, 45), (35, 38, 40)), style="hockey",
      walk=3.20, chase=4.35, dmg=30, atk=1.25, sight=15,
      passive="Неутомимый: не теряет темп, урон выше", ab="ЯРОСТЬ — рывок скорости при погоне"),
 dict(id='c00l', name="c00lkidd", cost=500, col=((230, 90, 80), (40, 40, 48), (30, 30, 36)), style="clown",
      walk=3.35, chase=4.25, dmg=24, atk=1.05, sight=14,
      passive="Заражение: рядом с ним стамина тратится быстрее", ab="УДАР О ЗЕМЛЮ — урон по площади"),
 dict(id='007n7', name="007n7", cost=700, col=((200, 190, 180), (30, 32, 40), (25, 25, 32)), style="hood",
      walk=3.30, chase=4.20, dmg=26, atk=1.15, sight=16,
      passive="Охотник: дольше помнит, где вас видел", ab="КАПКАН — ставит ловушку на пути"),
 dict(id='johndoe', name="JOHN DOE", cost=900, col=((160, 200, 200), (25, 35, 45), (20, 25, 32)), style="glitch",
      walk=3.25, chase=4.30, dmg=26, atk=1.2, sight=18,
      passive="Наблюдатель: видит дальше всех", ab="БЛИНК — телепорт к цели"),
 dict(id='1x1', name="1x1x1x1", cost=1200, col=((210, 210, 220), (60, 20, 60), (30, 20, 35)), style="glitch",
      walk=3.30, chase=4.28, dmg=28, atk=1.15, sight=15,
      passive="Порча: недочиненные генераторы медленно откатываются", ab="КОРРУПЦИЯ — зона замедления"),
]
ITEMS = {
 'medkit':  dict(n="Аптечка", cost=120, t='use', d="Восстанавливает 55 HP"),
 'energy':  dict(n="Энергетик", cost=100, t='use', d="Полная стамина + 8с без расхода"),
 'smokeb':  dict(n="Дымовая шашка", cost=150, t='use', d="6с невидимости"),
 'flare':   dict(n="Сигнальный фаер", cost=95, t='use', d="Ослепляет убийцу на 5с"),
 'trap':    dict(n="Капкан", cost=170, t='use', d="Обездвиживает убийцу на 3.5с"),
 'radio':   dict(n="Радио-приманка", cost=110, t='use', d="Уводит убийцу на шум"),
 'boots':   dict(n="Беговые кроссовки", cost=420, t='gear', d="+8% скорость, +30% регенерация стамины"),
 'vest':    dict(n="Бронежилет", cost=460, t='gear', d="+30 к максимальному HP"),
 'toolkit': dict(n="Набор инструментов", cost=520, t='gear', d="-1 линия в пазлах, +6с к таймеру"),
 'radar':   dict(n="Сканер частот", cost=390, t='gear', d="Генераторы и убийца всегда на карте"),
 'lantern': dict(n="Фонарь", cost=280, t='gear', d="Видно заметно дальше (меньше туман)"),
}
SLOT_KEYS = [pygame.K_q, pygame.K_f]
ITEM_KEYS = [pygame.K_1, pygame.K_2, pygame.K_3]

# ============================================================ СОХРАНЕНИЕ
DEF_SET = dict(diff='norm', gens=5, killer='jason', bots=4, sens=1.0, invert=0, smooth=6,
               fov=66, quality=1.0, third=0, bob=1, minimap=1, tips=1, tod=0, kspeed=1.0,
               sprint_toggle=0, hud=1)
def load():
    d = dict(coins=350, chars=['noob', 'guest'], killers=['jason'], items={}, gear=[],
             equip=[], char='noob', settings=dict(DEF_SET), stats=dict(wins=0, games=0, gens=0))
    try:
        with open(SAVE, 'r', encoding='utf-8') as f:
            j = json.load(f)
            for k in d:
                if k in j: d[k] = j[k]
            s = dict(DEF_SET); s.update(d['settings']); d['settings'] = s
    except Exception: pass
    return d
def save(d):
    try:
        with open(SAVE, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False)
    except Exception: pass
SAVEDATA = load()
ST = SAVEDATA['settings']

# ============================================================ ПАЗЛ
class WirePuzzle:
    PAL = [(255, 80, 80), (90, 180, 255), (120, 255, 120), (255, 220, 80), (220, 120, 255), (255, 150, 60)]
    def __init__(self, n, tl):
        self.n = max(2, n); self.cols = random.sample(self.PAL, self.n)
        o = list(range(self.n))
        for _ in range(60):
            random.shuffle(o)
            if all(o[i] != i for i in range(self.n)): break
        self.order = o; self.solved = {}; self.sel = None; self.err = 0
        self.tl = tl; self.time = tl; self.flash = 0.0
    def nodes(self):
        cx, cy = W//2, H//2+20; y0 = cy-((self.n-1)*54)//2
        return ([(cx-180, y0+i*54) for i in range(self.n)], [(cx+180, y0+i*54) for i in range(self.n)])
    def click(self, pos):
        L, R = self.nodes()
        for i, (x, y) in enumerate(L):
            if i in self.solved: continue
            if (pos[0]-x)**2+(pos[1]-y)**2 < 500: self.sel = i; return None
        if self.sel is not None:
            for j, (x, y) in enumerate(R):
                if j in self.solved.values(): continue
                if (pos[0]-x)**2+(pos[1]-y)**2 < 500:
                    if self.order[j] == self.sel:
                        self.solved[self.sel] = j; self.sel = None
                        return 'done' if len(self.solved) >= self.n else 'ok'
                    self.err += 1; self.sel = None; self.flash = .5; return 'fail'
        return None
    def update(self, dt):
        self.time -= dt; self.flash = max(0, self.flash-dt)
        return 'timeout' if self.time <= 0 else None
    def draw(self, s):
        ov = pygame.Surface((W, H), pygame.SRCALPHA); ov.fill((0, 0, 0, 170)); s.blit(ov, (0, 0))
        pw, ph = 500, self.n*54+170; px, py = W//2-pw//2, H//2+20-ph//2+10
        rr(s, (20, 23, 30), (px, py, pw, ph), 14)
        rr(s, (210, 70, 70) if self.flash > 0 else (80, 150, 200), (px, py, pw, ph), 14, 3)
        txt(s, "ВЗЛОМ ПАНЕЛИ", F30, (235, 240, 250), W//2, py+14, True)
        txt(s, "соедини одинаковые цвета: клик слева → клик справа", F13, (170, 182, 196), W//2, py+50, True)
        L, R = self.nodes()
        for i, j in self.solved.items():
            pygame.draw.line(s, self.cols[i], L[i], R[j], 7); pygame.draw.line(s, (255, 255, 255), L[i], R[j], 1)
        if self.sel is not None: pygame.draw.line(s, self.cols[self.sel], L[self.sel], pygame.mouse.get_pos(), 3)
        for i, (x, y) in enumerate(L):
            pygame.draw.circle(s, self.cols[i], (x, y), 15)
            pygame.draw.circle(s, (255, 255, 255) if self.sel == i else (18, 18, 20), (x, y), 15, 3)
        for j, (x, y) in enumerate(R):
            pygame.draw.circle(s, self.cols[self.order[j]], (x, y), 15)
            pygame.draw.circle(s, (18, 18, 20), (x, y), 15, 3)
        bx, by, bw = px+34, py+ph-58, pw-68
        rr(s, (44, 46, 52), (bx, by, bw, 14), 7)
        f = max(0, self.time/self.tl)
        rr(s, (90, 220, 120) if f > .35 else (235, 85, 70), (bx, by, int(bw*f), 14), 7)
        txt(s, "ошибок: %d      ESC — прервать" % self.err, F13, (200, 205, 212), W//2, by+20, True)

# ============================================================ ИГРА
class Game:
    def __init__(self):
        self.RW = int(480*ST['quality']); self.RH = int(self.RW*H/W)
        self.frame = pygame.Surface((self.RW, self.RH)).convert()
        self.night = ST['tod']
        build_sprites(self.night)
        self.TEX = TEXSETS[1 if self.night else 0]
        self.bg = self.make_bg()
        self.ch = next(c for c in SURV if c['id'] == SAVEDATA['char'])
        self.kd = next(k for k in KILLERS if k['id'] == ST['killer'])
        self.PSPR = [shade_set(f, self.night) for f in char_frames(self.ch['col'], self.ch['style'])]
        self.KSPR = [shade_set(f, self.night) for f in char_frames(self.kd['col'], self.kd['style'])]
        self.BSPR = [[shade_set(f, self.night) for f in char_frames(p)] for p in BOT_PAL]
        self.BDOWN = [[shade_set(f, self.night) for f in char_frames(p, downed=True)] for p in BOT_PAL]
        self.start()

    def make_bg(self):
        RW, RH = self.RW, self.RH
        bg = pygame.Surface((RW, RH*3))
        night = self.night
        for y in range(RH*3):
            t = (y-RH*1.5)/(RH*1.5)
            if t < 0:
                k = 1+t
                c = ((int(10+22*k), int(12+26*k), int(24+40*k)) if night else
                     (int(60+70*k), int(90+90*k), int(130+90*k)))
            else:
                k = 1-t
                c = ((int(12+22*k), int(16+22*k), int(12+18*k)) if night else
                     (int(40+52*k), int(70+60*k), int(36+38*k)))
            pygame.draw.line(bg, c, (0, y), (RW, y))
        if night:
            for _ in range(260):
                x, y = random.randrange(RW), random.randrange(int(RH*1.4))
                bg.set_at((x, y), (200, 210, 235))
        return bg

    # ---------------- init match ----------------
    def start(self):
        gen_world(random.randrange(1 << 30))
        free = [(x, y) for y in range(2, MH-2) for x in range(2, MW-2)
                if not is_wall(x, y) and not blocked(x+.5, y+.5, .35)]
        random.shuffle(free)
        gear = SAVEDATA['gear']
        self.gear = gear
        sp = free[0]
        self.px, self.py = sp[0]+.5, sp[1]+.5
        self.z = 0.0; self.vz = 0.0; self.grounded = True
        self.vx = self.vy = 0.0
        self.yaw = random.uniform(0, 6.28); self.pitch = 0.0
        self.tyaw, self.tpitch = self.yaw, 0.0
        self.camx, self.camy, self.camdist = self.px, self.py, 0.0
        self.maxhp = self.ch['hp'] + (30 if 'vest' in gear else 0) + (25 if self.ch['id'] == 'shed' else 0)
        self.hp = self.maxhp
        self.stam = 100.0; self.bob = 0.0; self.anim = 0.0
        self.hurt = 0.0; self.runtime = 0.0
        self.second_chance = (self.ch['id'] == 'twotime')
        self.first_hit = True
        ng = ST['gens']
        used = [sp]
        def far(md):
            for c in free:
                if all(math.dist(c, o) >= md for o in used): used.append(c); return c
            return random.choice(free)
        self.gens = [{'x': (c := far(14))[0]+.5, 'y': c[1]+.5, 'stage': 0, 'done': False, 'reg': 0.0}
                     for _ in range(ng)]
        e = far(22); self.exit = (e[0]+.5, e[1]+.5)
        kc = far(24)
        dm = {'easy': 0.88, 'norm': 1.0, 'hard': 1.12}[ST['diff']]
        self.ksp = ST['kspeed']*dm
        self.killer = dict(x=kc[0]+.5, y=kc[1]+.5, anim=0.0, cd=0.0, state='patrol', mem=0.0,
                           lx=kc[0]+.5, ly=kc[1]+.5, goal=None, stun=0.0, slow=0.0, rage=0.0,
                           abcd=8.0, target=None)
        self.bots = []
        for i in range(ST['bots']):
            c = far(8)
            self.bots.append(dict(x=c[0]+.5, y=c[1]+.5, hp=2, anim=0.0, goal=None, fear=0.0,
                                  alive=True, down=False, bleed=70.0, skin=i % len(BOT_PAL), boost=0.0))
        self.traps = []; self.walls = []; self.clones = []; self.zones = []
        self.fx = dict(speed=0, inf=0, invis=0, reveal=0, shield=0, silent=0, drain=0)
        self.cds = {a: 0.0 for a in self.ch['ab']}
        self.items = dict(SAVEDATA['items'])
        self.equip = [i for i in SAVEDATA['equip'] if self.items.get(i, 0) > 0][:3]
        self.puzzle = None; self.pgen = None; self.revive_t = 0.0
        self.state = 'play'; self.time = 0.0; self.escaped = 0; self.revived = 0
        self.bonus_coins = 0
        self.msg, self.msgt = "Почини %d генераторов и найди выход" % ng, 4.5
        self.hint = ""; self.third = bool(ST['third'])
        self.mmap = self.build_mmap()
        self.mm_on = bool(ST['minimap'])

    def build_mmap(self):
        s = pygame.Surface((MW*3, MH*3), pygame.SRCALPHA)
        s.fill((16, 20, 18, 165))
        for y in range(MH):
            for x in range(MW):
                if is_wall(x, y): pygame.draw.rect(s, (128, 132, 145, 235), (x*3, y*3, 3, 3))
        for (dx, dy, k) in DECOR:
            if k in ('tree', 'pine'): s.fill((40, 92, 48, 190), (int(dx*3), int(dy*3), 2, 2))
        return s

    # ---------------- utils ----------------
    def gdone(self): return sum(1 for g in self.gens if g['done'])
    def powered(self): return self.gdone() >= len(self.gens)
    def flash(self, t, d=3.0): self.msg, self.msgt = t, d
    def noise_at(self, x, y, p=1.0):
        k = self.killer
        if k['state'] != 'chase' and math.dist((k['x'], k['y']), (x, y)) < 22*p:
            k['state'] = 'search'; k['mem'] = 7.5; k['lx'], k['ly'] = x, y
    def near_gen(self):
        b, bd = None, 1.7
        for g in self.gens:
            d = math.dist((g['x'], g['y']), (self.px, self.py))
            if d < bd: bd, b = d, g
        return b
    def near_down(self):
        b, bd = None, 1.5
        for x in self.bots:
            if x['alive'] and x['down']:
                d = math.dist((x['x'], x['y']), (self.px, self.py))
                if d < bd: bd, b = d, x
        return b
    def spd_mult(self):
        m = self.ch['spd']
        if 'boots' in self.gear: m *= 1.08
        if self.fx['speed'] > 0: m *= 1.40
        if self.ch['id'] == 'elliot': m *= 1.0 + min(0.25, self.runtime*0.05)
        return m
    def sight_mult(self):
        m = 1.0
        if self.ch['id'] == 'taph': m *= 0.60
        if self.fx['invis'] > 0 or self.fx['silent'] > 0: m = 0.0
        return m

    # ---------------- abilities & items ----------------
    def use_ab(self, i):
        if i >= len(self.ch['ab']) or self.state != 'play' or self.puzzle: return
        a = self.ch['ab'][i]
        if self.cds[a] > 0: return
        k = self.killer; ok = True
        if a == 'heal':
            d = self.near_down()
            if d: d['down'] = False; d['hp'] = 1; d['bleed'] = 70; self.revived += 1; self.flash("Выживший поднят!")
            else: self.hp = min(self.maxhp, self.hp+45); self.flash("+45 HP")
        elif a == 'sprint': self.fx['speed'] = 7; self.fx['inf'] = 7; self.flash("Ускорение!")
        elif a == 'sword':
            if math.dist((k['x'], k['y']), (self.px, self.py)) < 2.6:
                k['stun'] = 2.5; self.knock(k, 1.8); self.flash("Убийца оглушён!")
            else: ok = False; self.flash("Слишком далеко")
        elif a == 'rally':
            for b in self.bots:
                if b['alive'] and math.dist((b['x'], b['y']), (self.px, self.py)) < 12: b['boost'] = 8
            self.fx['speed'] = 5; self.flash("Боевой клич!")
        elif a == 'weld':
            g = self.near_gen()
            if g and not g['done']:
                g['stage'] += 1
                if g['stage'] >= PUZZLES_PER_GEN: g['done'] = True; self.gen_ok()
                else: self.flash("Пазл пропущен %d/%d" % (g['stage'], PUZZLES_PER_GEN))
            else: ok = False; self.flash("Нет генератора рядом")
        elif a == 'wall':
            ax, ay = self.px+math.cos(self.yaw)*1.4, self.py+math.sin(self.yaw)*1.4
            self.walls.append([ax, ay, 12.0]); self.flash("Барьер установлен")
        elif a in ('blinkd', 'dash'):
            self.dash(3.0 if a == 'blinkd' else 3.6); self.flash("Рывок!")
        elif a == 'clone':
            self.clones.append([self.px, self.py, self.yaw+random.uniform(-1, 1), 7.0])
            self.noise_at(self.px, self.py, 2.0); self.flash("Обманка пущена!")
        elif a == 'push':
            if math.dist((k['x'], k['y']), (self.px, self.py)) < 3.0:
                self.knock(k, 3.2); k['slow'] = 3.5; self.flash("Мощный толчок!")
            else: ok = False; self.flash("Промах")
        elif a == 'smoke': self.fx['invis'] = 6; k['state'] = 'patrol'; k['mem'] = 0; self.flash("Дым!")
        elif a == 'invis': self.fx['invis'] = 5; self.fx['silent'] = 5; self.flash("Маскировка")
        elif a == 'scan': self.fx['reveal'] = 10; self.flash("Сканер активен")
        elif a == 'dice':
            r = random.choice(['hp', 'spd', 'sh', 'coin'])
            if r == 'hp': self.hp = min(self.maxhp, self.hp+40); self.flash("Кубик: +40 HP")
            elif r == 'spd': self.fx['speed'] = 8; self.flash("Кубик: ускорение")
            elif r == 'sh': self.fx['shield'] = 30; self.flash("Кубик: щит")
            else: self.bonus_coins += 45; self.flash("Кубик: +45 монет")
        elif a == 'jack':
            self.hp = min(self.maxhp, self.hp+35); self.bonus_coins += 60; self.flash("ДЖЕКПОТ! +60 монет")
        elif a == 'ward': self.fx['shield'] = 30; self.flash("Щит света")
        elif a == 'bless':
            self.hp = min(self.maxhp, self.hp+40)
            for b in self.bots:
                if b['alive'] and b['down'] and math.dist((b['x'], b['y']), (self.px, self.py)) < 6:
                    b['down'] = False; b['hp'] = 1; b['bleed'] = 70; self.revived += 1
            self.flash("Благословение")
        elif a == 'sense': self.fx['reveal'] = 4; self.flash("Чутьё...")
        if ok: self.cds[a] = AB[a]['cd']

    def use_item(self, i):
        if i >= len(self.equip) or self.puzzle: return
        key = self.equip[i]
        if self.items.get(key, 0) <= 0: return
        k = self.killer
        if key == 'medkit': self.hp = min(self.maxhp, self.hp+55); self.flash("Аптечка: +55 HP")
        elif key == 'energy': self.stam = 100; self.fx['inf'] = 8; self.flash("Энергетик!")
        elif key == 'smokeb': self.fx['invis'] = 6; k['state'] = 'patrol'; k['mem'] = 0; self.flash("Дымовая шашка")
        elif key == 'flare':
            if math.dist((k['x'], k['y']), (self.px, self.py)) < 9: k['slow'] = 5; k['state'] = 'patrol'; k['mem'] = 0
            self.flash("Фаер!")
        elif key == 'trap': self.traps.append([self.px, self.py, 60.0]); self.flash("Капкан поставлен")
        elif key == 'radio':
            tx = self.px+math.cos(self.yaw)*8; ty = self.py+math.sin(self.yaw)*8
            self.noise_at(tx, ty, 3.0); self.flash("Приманка сработала")
        self.items[key] -= 1
        SAVEDATA['items'] = dict(self.items); save(SAVEDATA)

    def dash(self, dist):
        dx, dy = math.cos(self.yaw), math.sin(self.yaw)
        for s in range(1, int(dist*10)):
            nx, ny = self.px+dx*.1, self.py+dy*.1
            if blocked(nx, ny): break
            self.px, self.py = nx, ny

    def knock(self, k, p):
        dx, dy = k['x']-self.px, k['y']-self.py
        d = math.hypot(dx, dy) or 1
        for s in range(int(p*8)):
            nx, ny = k['x']+dx/d*.12, k['y']+dy/d*.12
            if blocked(nx, ny, .3): break
            k['x'], k['y'] = nx, ny

    def gen_ok(self):
        self.flash("ГЕНЕРАТОР ЗАПУЩЕН  %d/%d" % (self.gdone(), len(self.gens)))
        SAVEDATA['stats']['gens'] += 1
        if self.powered(): self.flash("ПИТАНИЕ ЕСТЬ! БЕГИ К ВЫХОДУ", 6)

    # ---------------- update ----------------
    def update(self, dt, keys, grabbed):
        if self.state != 'play': return
        self.time += dt
        self.hurt = max(0, self.hurt-dt*2)
        if self.msgt > 0: self.msgt -= dt
        for f in self.fx: self.fx[f] = max(0, self.fx[f]-dt)
        for a in self.cds: self.cds[a] = max(0, self.cds[a]-dt)
        for w in self.walls: w[2] -= dt
        self.walls = [w for w in self.walls if w[2] > 0]
        for t in self.traps: t[2] -= dt
        self.traps = [t for t in self.traps if t[2] > 0]
        for c in self.clones:
            c[0] += math.cos(c[2])*3.4*dt; c[1] += math.sin(c[2])*3.4*dt; c[3] -= dt
            if blocked(c[0], c[1]): c[2] += 2.2
        self.clones = [c for c in self.clones if c[3] > 0]
        for z in self.zones: z[2] -= dt
        self.zones = [z for z in self.zones if z[2] > 0]
        if self.ch['id'] == 'dusek':
            self.hp = min(self.maxhp, self.hp+1.0*dt)

        # камера — плавный доворот («как в Baldi»)
        sm = min(1.0, dt*(3+ST['smooth']*2.2))
        da = (self.tyaw-self.yaw)
        self.yaw += da*sm
        self.pitch += (self.tpitch-self.pitch)*sm

        # ---- пазл ----
        if self.puzzle:
            r = self.puzzle.update(dt)
            if r == 'timeout':
                self.flash("Время вышло — панель сброшена"); self.noise_at(self.px, self.py, 1.5)
                self.puzzle = None; self.pgen = None
            elif math.dist((self.killer['x'], self.killer['y']), (self.px, self.py)) < 3.4:
                self.puzzle = None; self.pgen = None; self.flash("Убийца рядом — взлом прерван!")

        moving = False
        if not self.puzzle:
            f = (keys[pygame.K_w] or keys[pygame.K_UP]) - (keys[pygame.K_s] or keys[pygame.K_DOWN])
            r = keys[pygame.K_d] - keys[pygame.K_a]
            want = (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and (f or r)
            sprint = want and (self.stam > 1 or self.fx['inf'] > 0)
            base = (5.35 if sprint else 3.30)*self.spd_mult()
            drain = 26*(1.6 if self.fx['drain'] > 0 else 1.0)
            if sprint and self.fx['inf'] <= 0:
                self.stam = max(0, self.stam-drain*dt); self.runtime += dt
            else:
                self.stam = min(100, self.stam + 15*dt*(1.3 if 'boots' in self.gear else 1.0))
                self.runtime = max(0, self.runtime-dt*2)
            dx, dy = math.cos(self.yaw), math.sin(self.yaw)
            sx, sy = -dy, dx
            wx, wy = dx*f+sx*r, dy*f+sy*r
            n = math.hypot(wx, wy)
            if self.grounded:
                if n > 0.01:
                    wx, wy = wx/n*base, wy/n*base
                    moving = True
                else: wx = wy = 0.0
                acc = min(1.0, dt*14)
                self.vx += (wx-self.vx)*acc; self.vy += (wy-self.vy)*acc
            # прыжок: направление НЕ меняется в воздухе
            self.z += self.vz*dt; self.vz -= 15.5*dt
            if self.z <= 0: self.z = 0; self.vz = 0; self.grounded = True
            if abs(self.vx) > .02 or abs(self.vy) > .02:
                nx = self.px+self.vx*dt; ny = self.py+self.vy*dt
                if not blocked(nx, self.py) and not self.wall_block(nx, self.py): self.px = nx
                else: self.vx *= 0.2
                if not blocked(self.px, ny) and not self.wall_block(self.px, ny): self.py = ny
                else: self.vy *= 0.2
                sp = math.hypot(self.vx, self.vy)
                self.bob += dt*sp*2.6; self.anim += dt*sp*1.9
                if sp > 4.2 and random.random() < dt*1.2: self.noise_at(self.px, self.py, .7)
            d = self.near_down()
            if d and keys[pygame.K_e] and not moving:
                self.revive_t += dt
                if self.revive_t >= 3.0:
                    d['down'] = False; d['hp'] = 1; d['bleed'] = 70; d['fear'] = 6
                    self.revived += 1; self.revive_t = 0; self.flash("Выживший поднят!")
            else: self.revive_t = 0

        if self.powered() and math.dist((self.px, self.py), self.exit) < 1.3 and not self.puzzle:
            self.finish(True); return
        self.upd_killer(dt)
        for b in self.bots: self.upd_bot(b, dt)
        for g in self.gens:
            if not g['done'] and self.kd['id'] == '1x1' and g['stage'] > 0:
                g['reg'] += dt
                if g['reg'] > 26: g['reg'] = 0; g['stage'] -= 1; self.flash("Порча откатила генератор!")
        if self.hp <= 0:
            if self.second_chance:
                self.second_chance = False; self.hp = 35; self.fx['speed'] = 5
                self.flash("ВТОРОЙ ШАНС!"); self.knock(self.killer, 2.0)
            else: self.finish(False); return
        self.hint = self.calc_hint(moving)

    def wall_block(self, x, y):
        for w in self.walls:
            if (x-w[0])**2+(y-w[1])**2 < 0.36: return True
        return False

    def jump(self):
        if self.grounded and not self.puzzle and self.stam > 8:
            self.grounded = False; self.vz = 5.0; self.stam -= 8

    def calc_hint(self, moving):
        if self.near_down(): return "Удерживай E — поднять выжившего (%d%%)" % int(self.revive_t/3*100)
        g = self.near_gen()
        if g and not g['done']: return "E — взлом панели   (%d/%d пазлов)" % (g['stage'], PUZZLES_PER_GEN)
        if self.powered(): return "Питание есть! Ищи ворота EXIT (белый маркер на карте)"
        k = self.killer
        if math.dist((k['x'], k['y']), (self.px, self.py)) < 8:
            return "УБИЙЦА РЯДОМ! Беги по кривой, прячься за строениями"
        if self.stam < 22: return "Стамина низкая — отпусти Shift, чтобы восстановиться"
        return "Осталось генераторов: %d   •   Space — прыжок, V — вид" % (len(self.gens)-self.gdone())

    def steer(self, e, tx, ty, sp, dt):
        dx, dy = tx-e['x'], ty-e['y']
        d = math.hypot(dx, dy)
        if d < .05: return
        base = math.atan2(dy, dx)
        for off in (0, .35, -.35, .75, -.75, 1.25, -1.25, 1.9, -1.9, 2.7, -2.7):
            a = base+off
            nx, ny = e['x']+math.cos(a)*sp*dt, e['y']+math.sin(a)*sp*dt
            if not blocked(nx, ny, .30):
                e['x'], e['y'] = nx, ny; e['anim'] += dt*sp*2.0; return

    def killer_sees(self, x, y, is_player):
        k = self.killer
        rr_ = self.kd['sight']*(0.65 if self.night else 1.0)
        if is_player:
            m = self.sight_mult()
            if m <= 0: return False
            rr_ *= m
        else: rr_ *= .8
        return math.dist((k['x'], k['y']), (x, y)) < rr_ and los(k['x'], k['y'], x, y)

    def upd_killer(self, dt):
        k = self.killer
        for a in ('cd', 'stun', 'slow', 'rage', 'abcd'): k[a] = max(0, k[a]-dt)
        for t in self.traps:
            if math.dist((k['x'], k['y']), (t[0], t[1])) < .8 and t[2] > 0:
                k['stun'] = 3.5; t[2] = 0; self.flash("Капкан сработал!")
        if k['stun'] > 0: return
        best, bd = None, 1e9
        if self.killer_sees(self.px, self.py, True):
            bd = math.dist((k['x'], k['y']), (self.px, self.py)); best = ('p', None)
        for b in self.bots:
            if b['alive'] and not b['down'] and self.killer_sees(b['x'], b['y'], False):
                d = math.dist((k['x'], k['y']), (b['x'], b['y']))*.85
                if d < bd: bd, best = d, ('b', b)
        for c in self.clones:
            d = math.dist((k['x'], k['y']), (c[0], c[1]))
            if d < 12 and d*.7 < bd and los(k['x'], k['y'], c[0], c[1]): bd, best = d*.7, ('c', c)
        if best:
            k['target'] = best; k['state'] = 'chase'; k['mem'] = 5.0 + (3 if self.kd['id'] == '007n7' else 0)
            k['lx'], k['ly'] = ((self.px, self.py) if best[0] == 'p' else
                                ((best[1]['x'], best[1]['y']) if best[0] == 'b' else (best[1][0], best[1][1])))
        else:
            k['mem'] -= dt
            if k['mem'] <= 0 and k['state'] != 'patrol':
                k['state'] = 'patrol'; k['target'] = None; k['goal'] = None
        if k['state'] in ('chase', 'search'): tx, ty = k['lx'], k['ly']
        else:
            if k['goal'] is None or math.dist((k['x'], k['y']), k['goal']) < 1.4:
                todo = [g for g in self.gens if not g['done']]
                k['goal'] = ((random.choice(todo)['x'], random.choice(todo)['y']) if todo and random.random() < .65
                             else (random.uniform(3, MW-3), random.uniform(3, MH-3)))
            tx, ty = k['goal']
        sp = (self.kd['chase'] if k['state'] == 'chase' else self.kd['walk'])*self.ksp
        if k['rage'] > 0: sp *= 1.18
        if k['slow'] > 0: sp *= .5
        for z in self.zones:
            if math.dist((k['x'], k['y']), (z[0], z[1])) < 3: sp *= 1.0
        self.steer(k, tx, ty, sp, dt)
        # абилка убийцы
        if k['abcd'] <= 0 and k['state'] == 'chase':
            kid = self.kd['id']; pd = math.dist((k['x'], k['y']), (self.px, self.py))
            if kid == 'jason': k['rage'] = 6; k['abcd'] = 22; self.flash("JASON В ЯРОСТИ!", 2)
            elif kid == 'c00l' and pd < 4:
                self.damage(16); k['abcd'] = 16; self.flash("Удар о землю!", 2)
            elif kid == '007n7' and pd < 14:
                self.zones.append([self.px+random.uniform(-2, 2), self.py+random.uniform(-2, 2), 18, 'trap'])
                k['abcd'] = 20
            elif kid == 'johndoe' and 5 < pd < 13:
                dx, dy = self.px-k['x'], self.py-k['y']; d = math.hypot(dx, dy)
                for s in range(int(d*8)):
                    nx, ny = k['x']+dx/d*.12, k['y']+dy/d*.12
                    if blocked(nx, ny, .3): break
                    k['x'], k['y'] = nx, ny
                k['abcd'] = 24; self.flash("JOHN DOE ТЕЛЕПОРТИРОВАЛСЯ!", 2)
            elif kid == '1x1' and pd < 10:
                self.zones.append([self.px, self.py, 8, 'slow']); k['abcd'] = 20; self.flash("Зона коррупции!", 2)
        for z in self.zones:
            if z[3] == 'slow' and math.dist((self.px, self.py), (z[0], z[1])) < 3.2: self.fx['drain'] = .2
            if z[3] == 'trap' and math.dist((self.px, self.py), (z[0], z[1])) < .8:
                z[2] = 0; self.vx = self.vy = 0; self.damage(10); self.flash("Ты в капкане убийцы!")
        if self.kd['id'] == 'c00l' and math.dist((k['x'], k['y']), (self.px, self.py)) < 7:
            self.fx['drain'] = .2
        # атака
        if k['cd'] <= 0:
            if (self.fx['invis'] <= 0 and math.dist((k['x'], k['y']), (self.px, self.py)) < 1.35
                    and los(k['x'], k['y'], self.px, self.py)):
                k['cd'] = self.kd['atk']
                dmg = self.kd['dmg']
                if self.ch['id'] == 'guest' and self.first_hit: dmg *= .5; self.first_hit = False
                if self.ch['id'] == 'chance' and random.random() < .25:
                    self.flash("УДАЧА! Удар прошёл мимо")
                else: self.damage(dmg)
                self.knock(k, -1.0)
                dxp, dyp = self.px-k['x'], self.py-k['y']; d = math.hypot(dxp, dyp) or 1
                if not blocked(self.px+dxp/d*.6, self.py+dyp/d*.6):
                    self.px += dxp/d*.6; self.py += dyp/d*.6
                if self.puzzle: self.puzzle = None; self.pgen = None
            else:
                for b in self.bots:
                    if b['alive'] and not b['down'] and math.dist((k['x'], k['y']), (b['x'], b['y'])) < 1.2:
                        k['cd'] = self.kd['atk']*.9; b['hp'] -= 1; b['fear'] = 10
                        if b['hp'] <= 0:
                            b['down'] = True; b['bleed'] = 70; k['target'] = None; k['mem'] = 1.2
                            self.flash("Выживший повержен — подними его (E)")
                        break

    def damage(self, dmg):
        if self.fx['shield'] > 0:
            self.fx['shield'] = 0; self.flash("ЩИТ ПОГЛОТИЛ УДАР!"); return
        self.hp -= dmg; self.hurt = 1.0; self.flash("ТЕБЯ УДАРИЛИ!", 1.6)

    def upd_bot(self, b, dt):
        if not b['alive']: return
        b['boost'] = max(0, b['boost']-dt)
        if b['down']:
            b['bleed'] -= dt
            if b['bleed'] <= 0: b['alive'] = False; self.flash("Выживший истёк кровью...")
            return
        k = self.killer
        if math.dist((k['x'], k['y']), (b['x'], b['y'])) < 9 and los(k['x'], k['y'], b['x'], b['y']): b['fear'] = 5
        b['fear'] = max(0, b['fear']-dt)
        if self.powered():
            self.steer(b, self.exit[0], self.exit[1], 3.0, dt)
            if math.dist((b['x'], b['y']), self.exit) < 1.2:
                b['alive'] = False; self.escaped += 1; self.flash("Выживший сбежал!")
            return
        if b['fear'] > 0:
            ax, ay = b['x']-k['x'], b['y']-k['y']
            d = math.hypot(ax, ay) or 1
            self.steer(b, b['x']+ax/d*6, b['y']+ay/d*6, 4.6+b['boost'], dt)
        else:
            if b['goal'] is None or math.dist((b['x'], b['y']), b['goal']) < 1.2:
                b['goal'] = (random.uniform(3, MW-3), random.uniform(3, MH-3))
            self.steer(b, b['goal'][0], b['goal'][1], 2.0, dt)

    def finish(self, win):
        self.state = 'win' if win else 'lose'
        base = self.gdone()*45 + self.escaped*55 + self.revived*40 + int(self.time)//2 + self.bonus_coins
        if win: base += 250
        if self.ch['id'] == 'chance': base = int(base*1.25)
        self.reward = base
        SAVEDATA['coins'] += base
        SAVEDATA['stats']['games'] += 1
        if win: SAVEDATA['stats']['wins'] += 1
        SAVEDATA['items'] = dict(self.items)
        save(SAVEDATA)

    # ---------------- камера ----------------
    def camera(self):
        if not self.third:
            self.camx, self.camy = self.px, self.py
            return self.px, self.py, self.z + math.sin(self.bob)*0.035*ST['bob']
        want = 3.0
        dx, dy = -math.cos(self.yaw), -math.sin(self.yaw)
        dist = want
        s = 0.15
        while s < want:
            if blocked(self.px+dx*s, self.py+dy*s, .22, decor=False): dist = max(0.6, s-0.25); break
            s += 0.15
        self.camdist += (dist-self.camdist)*min(1, 0.016*10 if False else 0.25)
        tx, ty = self.px+dx*self.camdist, self.py+dy*self.camdist
        self.camx += (tx-self.camx)*0.35
        self.camy += (ty-self.camy)*0.35
        return self.camx, self.camy, self.z + 0.30

    # ---------------- рендер ----------------
    def render(self):
        RW, RH = self.RW, self.RH
        fr = self.frame
        cx, cy, camz = self.camera()
        plane = PLANE_BASE*(ST['fov']/66.0)
        pitch = int(self.pitch + (math.sin(self.bob)*2.2*ST['bob'] if not self.third else 0))
        fog = (0.62 if self.night else 0.42)*(0.72 if 'lantern' in self.gear else 1.0)
        fr.blit(self.bg, (0, -RH+pitch))
        dirx, diry = math.cos(self.yaw), math.sin(self.yaw)
        plx, ply = -diry*plane, dirx*plane
        zbuf = [1e9]*RW
        TEX = self.TEX
        for x in range(RW):
            cam = 2.0*x/RW-1.0
            rdx, rdy = dirx+plx*cam, diry+ply*cam
            mx, my = int(cx), int(cy)
            ddx = abs(1/rdx) if rdx else 1e30
            ddy = abs(1/rdy) if rdy else 1e30
            if rdx < 0: stx, sdx = -1, (cx-mx)*ddx
            else: stx, sdx = 1, (mx+1-cx)*ddx
            if rdy < 0: sty, sdy = -1, (cy-my)*ddy
            else: sty, sdy = 1, (my+1-cy)*ddy
            side = 0
            for _ in range(140):
                if sdx < sdy: sdx += ddx; mx += stx; side = 0
                else: sdy += ddy; my += sty; side = 1
                if is_wall(mx, my): break
            perp = (sdx-ddx) if side == 0 else (sdy-ddy)
            if perp < 0.02: perp = 0.02
            zbuf[x] = perp
            lh = RH/perp
            if lh < 1.2: continue
            wx = (cy+perp*rdy) if side == 0 else (cx+perp*rdx)
            wx -= math.floor(wx)
            tx = int(wx*64)
            if (side == 0 and rdx > 0) or (side == 1 and rdy < 0): tx = 63-tx
            sh = max(0, min(SHADES-1, int(perp*fog)+(1 if side else 0)))
            yc = RH*0.5+pitch+camz*RH/perp
            fr.blit(pygame.transform.scale(TEX[tex_for(mx, my)][sh][tx], (1, int(lh))),
                    (x, int(yc-lh/2)))
        self.sprites(zbuf, cx, cy, camz, dirx, diry, plx, ply, pitch, plane, fog)
        return fr

    def sprites(self, zbuf, cx, cy, camz, dirx, diry, plx, ply, pitch, plane, fog):
        RW, RH = self.RW, self.RH
        it = []
        vd = 34 if not self.night else 24
        for (dx, dy, k) in DECOR:
            ddx, ddy = dx-cx, dy-cy
            if ddx*ddx+ddy*ddy > vd*vd: continue
            if ddx*dirx+ddy*diry < -1.5: continue
            it.append((dx, dy, DECOR_SPR[k], DECOR_KINDS[k][0], 0.0))
        for g in self.gens:
            it.append((g['x'], g['y'], GEN_SPR[min(g['stage'], PUZZLES_PER_GEN)], 0.95, 0.0))
        it.append((self.exit[0], self.exit[1], DOOR_SPR[1 if self.powered() else 0], 1.55, 0.0))
        k = self.killer
        it.append((k['x'], k['y'], self.KSPR[int(k['anim']) % 4], 1.22, 0.0))
        for b in self.bots:
            if b['alive']:
                src = self.BDOWN if b['down'] else self.BSPR
                it.append((b['x'], b['y'], src[b['skin']][int(b['anim']) % 4], .75 if b['down'] else 1.12, 0.0))
        for c in self.clones:
            it.append((c[0], c[1], self.PSPR[int(self.anim) % 4], 1.10, 0.0))
        for w in self.walls:
            it.append((w[0], w[1], DECOR_SPR['crate'], 1.1, 0.0))
        for t in self.traps:
            it.append((t[0], t[1], DECOR_SPR['rock'], .4, 0.0))
        if self.third:
            it.append((self.px, self.py, self.PSPR[int(self.anim) % 4], 1.15, self.z))
        it.sort(key=lambda s: -((s[0]-cx)**2+(s[1]-cy)**2))
        inv = 1.0/(plx*diry-dirx*ply+1e-9)
        KH = (RW/(2*plane))/RH
        fr = self.frame
        for sx, sy, st, hs, zs in it:
            rx, ry = sx-cx, sy-cy
            tX = inv*(diry*rx-dirx*ry); tY = inv*(-ply*rx+plx*ry)
            if tY < 0.25: continue
            lh = RH/tY
            sph = int(lh*hs)
            if sph < 2: continue
            s0 = st[0]
            spw = int(sph*(s0.get_width()/s0.get_height())*KH)
            if spw < 1 or spw > 2600: continue
            scrx = int((RW/2)*(1+tX/tY))
            bottom = RH*0.5 + lh*0.5 + pitch + (camz-zs)*RH/tY
            top = int(bottom-sph)
            shi = max(0, min(SHADES-1, int(tY*fog)))
            sc = pygame.transform.scale(st[shi], (spw, sph))
            x0 = scrx-spw//2
            i = 0
            while i < spw:
                px = x0+i
                if 0 <= px < RW and tY < zbuf[px]:
                    j = i
                    while j < spw:
                        p2 = x0+j
                        if not (0 <= p2 < RW and tY < zbuf[p2]): break
                        j += 1
                    fr.blit(sc, (x0+i, top), (i, 0, j-i, sph)); i = j
                else: i += 1

    # ---------------- HUD ----------------
    def hud(self, s):
        k = self.killer
        kd = math.dist((k['x'], k['y']), (self.px, self.py))
        dg = max(0.0, 1.0-kd/10.0)
        a = int(80*dg*(.6+.4*math.sin(self.time*7))+130*self.hurt)
        if self.fx['invis'] > 0: a = max(a, 45)
        if a > 4:
            v = pygame.Surface((W, H), pygame.SRCALPHA)
            col = (30, 130, 170, min(150, a)) if self.fx['invis'] > 0 else (160, 0, 0, min(185, a))
            pygame.draw.rect(v, col, (0, 0, W, H), 80); s.blit(v, (0, 0))
        if not self.third:
            pygame.draw.circle(s, (235, 235, 235), (W//2, H//2), 2)
        if ST['hud'] == 0:
            return
        # верхняя панель задач
        pw = 300
        rr(s, (14, 16, 22, 210), (W//2-pw//2, 8, pw, 56), 12)
        rr(s, (70, 80, 96), (W//2-pw//2, 8, pw, 56), 12, 2)
        done = self.gdone(); tot = len(self.gens)
        txt(s, "ГЕНЕРАТОРЫ  %d / %d" % (done, tot), F24,
            (120, 255, 150) if self.powered() else (238, 238, 240), W//2, 14, True)
        bx = W//2-pw//2+16
        for i in range(tot):
            c = (90, 240, 130) if self.gens[i]['done'] else (200, 70, 60)
            seg = (pw-32)//tot-4
            rr(s, c, (bx+i*(seg+4), 46, seg, 8), 4)
        if self.powered(): txt(s, "ВОРОТА ОТКРЫТЫ — БЕГИ!", F15, (130, 255, 160), W//2, 68, True)
        # здоровье/стамина
        rr(s, (12, 14, 20, 200), (18, H-104, 300, 86), 12)
        txt(s, self.ch['name'], F17, (255, 225, 150), 30, H-100)
        txt(s, "3-е лицо" if self.third else "1-е лицо", F13, (170, 180, 195), 240, H-98)
        rr(s, (44, 44, 50), (30, H-76, 276, 18), 9)
        rr(s, (220, 60, 60), (30, H-76, int(276*max(0, self.hp)/self.maxhp), 18), 9)
        txt(s, "HP %d/%d" % (max(0, int(self.hp)), self.maxhp), F13, (255, 255, 255), 36, H-74)
        rr(s, (44, 44, 50), (30, H-52, 276, 12), 6)
        cst = (120, 220, 255) if self.fx['inf'] > 0 else (245, 205, 80)
        rr(s, cst, (30, H-52, int(276*self.stam/100), 12), 6)
        txt(s, "Время %ds   Монеты +%d" % (int(self.time), self.gdone()*45+self.bonus_coins),
            F13, (185, 190, 200), 30, H-34)
        # абилки
        n = len(self.ch['ab'])
        bx = W//2-(n*92+len(self.equip)*70)//2
        for i, ab in enumerate(self.ch['ab']):
            r = pygame.Rect(bx+i*92, H-96, 84, 62)
            ready = self.cds[ab] <= 0
            rr(s, (22, 25, 32, 220), r, 10)
            rr(s, (110, 220, 150) if ready else (72, 74, 84), r, 10, 2)
            if not ready:
                f = self.cds[ab]/AB[ab]['cd']
                ov = pygame.Surface((r.w-4, int((r.h-4)*f)), pygame.SRCALPHA); ov.fill((0, 0, 0, 175))
                s.blit(ov, (r.x+2, r.y+2))
                txt(s, "%.0f" % self.cds[ab], F20, (245, 220, 130), r.centerx, r.centery-8, True)
            txt(s, ["Q", "F"][i], F15, (255, 230, 140), r.x+6, r.y+4)
            nm = AB[ab]['n']
            txt(s, nm if len(nm) < 14 else nm[:13]+".", F11_, (215, 218, 225), r.centerx, r.bottom-15, True)
        for i, key in enumerate(self.equip):
            r = pygame.Rect(bx+n*92+i*70, H-96, 62, 62)
            cnt = self.items.get(key, 0)
            rr(s, (22, 25, 32, 220), r, 10)
            rr(s, (200, 180, 110) if cnt > 0 else (60, 62, 70), r, 10, 2)
            txt(s, str(i+1), F15, (255, 230, 140), r.x+5, r.y+3)
            txt(s, "x%d" % cnt, F15, (255, 255, 255), r.right-30, r.y+3)
            nm = ITEMS[key]['n']
            txt(s, nm[:9], F11_, (210, 214, 222), r.centerx, r.bottom-15, True)
        # сообщение / подсказка
        if self.msgt > 0:
            t = F20.render(self.msg, True, (255, 236, 190))
            rr(s, (0, 0, 0, 150), (W//2-t.get_width()//2-14, 84, t.get_width()+28, 30), 8)
            s.blit(t, (W//2-t.get_width()//2, 89))
        if ST['tips']:
            t = F15.render(self.hint, True, (255, 246, 208))
            rr(s, (0, 0, 0, 140), (W//2-t.get_width()//2-12, H-130, t.get_width()+24, 26), 8)
            s.blit(t, (W//2-t.get_width()//2, H-127))
        # эффекты
        ef = []
        if self.fx['invis'] > 0: ef.append(("НЕВИДИМОСТЬ", self.fx['invis'], (120, 220, 255)))
        if self.fx['speed'] > 0: ef.append(("УСКОРЕНИЕ", self.fx['speed'], (255, 220, 120)))
        if self.fx['inf'] > 0: ef.append(("БЕСКОНЕЧНЫЙ БЕГ", self.fx['inf'], (150, 240, 255)))
        if self.fx['shield'] > 0: ef.append(("ЩИТ", self.fx['shield'], (200, 200, 255)))
        if self.fx['reveal'] > 0: ef.append(("ОБЗОР", self.fx['reveal'], (255, 170, 255)))
        if k['stun'] > 0: ef.append(("УБИЙЦА ОГЛУШЁН", k['stun'], (255, 120, 120)))
        if k['rage'] > 0: ef.append(("ЯРОСТЬ УБИЙЦЫ", k['rage'], (255, 90, 60)))
        for i, (nm, v, c) in enumerate(ef):
            txt(s, "%s  %.1f" % (nm, v), F13, c, 22, 108+i*20)
        # прогресс-бары
        g = self.near_gen()
        if g and not g['done'] and not self.puzzle:
            rr(s, (30, 32, 38), (W//2-160, H-160, 320, 14), 7)
            rr(s, (95, 225, 130), (W//2-160, H-160, int(320*g['stage']/PUZZLES_PER_GEN), 14), 7)
        if self.revive_t > 0:
            rr(s, (30, 32, 38), (W//2-120, H-160, 240, 14), 7)
            rr(s, (120, 185, 255), (W//2-120, H-160, int(240*self.revive_t/3), 14), 7)
        # миникарта
        if self.mm_on:
            sz = 196
            mm = pygame.transform.smoothscale(self.mmap, (sz, sz))
            ox, oy = W-sz-16, 16
            sc = sz/MW
            show = self.fx['reveal'] > 0 or 'radar' in self.gear or self.ch['id'] == 'builder'
            for gg in self.gens:
                if gg['done'] or show or math.dist((gg['x'], gg['y']), (self.px, self.py)) < 10:
                    pygame.draw.circle(mm, (80, 255, 120) if gg['done'] else (255, 90, 80),
                                       (int(gg['x']*sc), int(gg['y']*sc)), 3)
            pygame.draw.rect(mm, (90, 255, 160) if self.powered() else (185, 185, 190),
                             (int(self.exit[0]*sc)-3, int(self.exit[1]*sc)-3, 7, 7))
            for b in self.bots:
                if b['alive']:
                    pygame.draw.circle(mm, (255, 150, 60) if b['down'] else (110, 180, 255),
                                       (int(b['x']*sc), int(b['y']*sc)), 2)
            if kd < 12 or show:
                pygame.draw.circle(mm, (255, 50, 50), (int(k['x']*sc), int(k['y']*sc)), 3)
            pygame.draw.circle(mm, (255, 255, 255), (int(self.px*sc), int(self.py*sc)), 3)
            pygame.draw.line(mm, (255, 255, 255), (self.px*sc, self.py*sc),
                             (self.px*sc+math.cos(self.yaw)*9, self.py*sc+math.sin(self.yaw)*9), 2)
            s.blit(mm, (ox, oy))
            rr(s, (80, 88, 104), (ox, oy, sz, sz), 6, 2)
            txt(s, "TAB карта • V вид • ESC пауза • F11 фулскрин", F11_, (200, 204, 212), ox, oy+sz+4)
        if self.puzzle: self.puzzle.draw(s)

# ============================================================ ИНТЕРФЕЙС
def bg_menu(s, title, sub=""):
    s.fill((10, 11, 16))
    for i in range(0, H, 4):
        c = 12+int(18*math.sin(i*0.01+pygame.time.get_ticks()*0.0006))
        pygame.draw.line(s, (c, c+2, c+7), (0, i), (W, i))
    txt(s, title, F44, (228, 62, 62), W//2, 34, True)
    if sub: txt(s, sub, F17, (170, 176, 190), W//2, 88, True)

class Btn:
    def __init__(self, x, y, w, h, label, val=None, sub="", col=(70, 80, 100)):
        self.r = pygame.Rect(x, y, w, h); self.label = label; self.val = val; self.sub = sub; self.col = col
    def draw(self, s, sel=False):
        m = self.r.collidepoint(pygame.mouse.get_pos())
        rr(s, (30, 34, 44) if not (m or sel) else (52, 60, 78), self.r, 10)
        rr(s, (245, 205, 110) if (m or sel) else self.col, self.r, 10, 2)
        txt(s, self.label, F20, (240, 242, 248), self.r.x+14, self.r.y+self.r.h//2-13)
        if self.sub: txt(s, self.sub, F13, (170, 178, 192), self.r.x+14, self.r.y+self.r.h-18)
    def hit(self, p): return self.r.collidepoint(p)

SETTINGS_LIST = [
 ('diff', "Сложность", ['easy', 'norm', 'hard'], {'easy': "Лёгкая", 'norm': "Нормальная", 'hard': "Кошмар"}),
 ('gens', "Генераторов", list(range(3, 8)), None),
 ('bots', "Ботов-выживших", list(range(0, 7)), None),
 ('killer', "Убийца", [k['id'] for k in KILLERS], {k['id']: k['name'] for k in KILLERS}),
 ('kspeed', "Скорость убийцы", [0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.2], None),
 ('sens', "Чувствительность", [round(0.2+0.1*i, 1) for i in range(30)], None),
 ('smooth', "Плавность камеры", list(range(0, 11)), None),
 ('invert', "Инверсия оси Y", [0, 1], {0: "Выкл", 1: "Вкл"}),
 ('fov', "Поле зрения", list(range(55, 106, 5)), None),
 ('quality', "Качество рендера", [0.6, 0.8, 1.0, 1.2, 1.5], None),
 ('tod', "Время суток", [0, 1], {0: "День", 1: "Ночь"}),
 ('third', "Стартовый вид", [0, 1], {0: "1-е лицо", 1: "3-е лицо"}),
 ('bob', "Покачивание камеры", [0, 1], {0: "Выкл", 1: "Вкл"}),
 ('minimap', "Миникарта", [0, 1], {0: "Выкл", 1: "Вкл"}),
 ('tips', "Подсказки", [0, 1], {0: "Выкл", 1: "Вкл"}),
 ('hud', "Интерфейс", [0, 1], {0: "Минимальный", 1: "Полный"}),
]

def draw_settings(s, sel, scroll):
    bg_menu(s, "НАСТРОЙКИ", "← → изменить • ↑ ↓ выбор • ESC назад")
    y = 130
    vis = SETTINGS_LIST[scroll:scroll+12]
    for i, (key, name, vals, disp) in enumerate(vis):
        idx = i+scroll
        r = pygame.Rect(W//2-330, y, 660, 38)
        act = idx == sel
        rr(s, (34, 38, 50) if act else (22, 25, 33), r, 8)
        if act: rr(s, (245, 205, 110), r, 8, 2)
        v = ST[key]
        vs = disp[v] if disp else (str(v) if not isinstance(v, float) else "%.2f" % v)
        txt(s, name, F20, (235, 238, 245), r.x+16, r.y+9)
        txt(s, "◀  %s  ▶" % vs, F20, (255, 226, 150), r.right-40-F20.size("◀  %s  ▶" % vs)[0], r.y+9)
        y += 42
    txt(s, "F11 — полноэкранный режим (работает везде)", F15, (150, 160, 175), W//2, H-46, True)

def adj(key, d):
    for k, name, vals, disp in SETTINGS_LIST:
        if k == key:
            try: i = vals.index(ST[key])
            except ValueError: i = 0
            ST[key] = vals[max(0, min(len(vals)-1, i+d))]
            save(SAVEDATA); return

# ============================================================ MAIN
def main():
    global W, H
    state = 'menu'; game = None; sel = 0; scroll = 0
    shop_tab = 0; grabbed = False
    fs = False
    msg = ""; msgt = 0
    def grab(on):
        nonlocal grabbed
        grabbed = on; pygame.event.set_grab(on); pygame.mouse.set_visible(not on)
    grab(False)
    mbtns = []

    while True:
        dt = min(clock.tick(120)/1000.0, 0.05)
        mouse = pygame.mouse.get_pos()
        events = pygame.event.get()
        for e in events:
            if e.type == pygame.QUIT: save(SAVEDATA); pygame.quit(); sys.exit()
            if e.type == pygame.KEYDOWN:
                k = e.key
                if k == pygame.K_F11:
                    fs = not fs; pygame.display.toggle_fullscreen(); continue
                # ---------- меню ----------
                if state == 'menu':
                    if k in (pygame.K_DOWN, pygame.K_s): sel = (sel+1) % 6
                    if k in (pygame.K_UP, pygame.K_w): sel = (sel-1) % 6
                    if k in (pygame.K_RETURN, pygame.K_SPACE):
                        state = ['start', 'roster', 'shop', 'inv', 'settings', 'quit'][sel]
                        sel = 0; scroll = 0
                    if k == pygame.K_ESCAPE: save(SAVEDATA); pygame.quit(); sys.exit()
                elif state in ('roster', 'shop', 'inv', 'help'):
                    if k == pygame.K_ESCAPE: state = 'menu'; sel = 0
                    if state == 'shop' and k in (pygame.K_LEFT, pygame.K_RIGHT):
                        shop_tab = (shop_tab + (1 if k == pygame.K_RIGHT else -1)) % 3
                elif state == 'settings':
                    if k in (pygame.K_DOWN, pygame.K_s):
                        sel = min(len(SETTINGS_LIST)-1, sel+1)
                        if sel-scroll > 11: scroll += 1
                    if k in (pygame.K_UP, pygame.K_w):
                        sel = max(0, sel-1)
                        if sel < scroll: scroll -= 1
                    if k in (pygame.K_LEFT, pygame.K_a): adj(SETTINGS_LIST[sel][0], -1)
                    if k in (pygame.K_RIGHT, pygame.K_d): adj(SETTINGS_LIST[sel][0], 1)
                    if k == pygame.K_ESCAPE: state = 'menu'; sel = 4
                elif state == 'play':
                    if k == pygame.K_ESCAPE:
                        if game.puzzle: game.puzzle = None; game.pgen = None; grab(True)
                        else: state = 'pause'; sel = 0; grab(False)
                    elif k == pygame.K_TAB: game.mm_on = not game.mm_on
                    elif k == pygame.K_v and not game.puzzle:
                        game.third = not game.third
                        game.camdist = 0.0; game.camx, game.camy = game.px, game.py
                        game.flash("Вид: "+("3-е лицо" if game.third else "1-е лицо"), 2)
                    elif k == pygame.K_SPACE: game.jump()
                    elif k == pygame.K_e and not game.puzzle and game.state == 'play':
                        g = game.near_gen()
                        if g and not g['done']:
                            n = 4
                            if game.ch['id'] == 'noob': n -= 1
                            if 'toolkit' in game.gear: n -= 1
                            tl = 22 + (8 if game.ch['id'] == 'builder' else 0) + (6 if 'toolkit' in game.gear else 0)
                            if game.ch['id'] == 'noob': tl *= 1.15
                            game.puzzle = WirePuzzle(max(2, n), tl); game.pgen = g; grab(False)
                            game.flash("Пазл %d из %d" % (g['stage']+1, PUZZLES_PER_GEN), 2.5)
                    elif k in SLOT_KEYS: game.use_ab(SLOT_KEYS.index(k))
                    elif k in ITEM_KEYS: game.use_item(ITEM_KEYS.index(k))
                elif state == 'pause':
                    if k in (pygame.K_DOWN, pygame.K_s): sel = (sel+1) % 4
                    if k in (pygame.K_UP, pygame.K_w): sel = (sel-1) % 4
                    if k == pygame.K_ESCAPE: state = 'play'; grab(not bool(game.puzzle))
                    if k in (pygame.K_RETURN, pygame.K_SPACE):
                        if sel == 0: state = 'play'; grab(not bool(game.puzzle))
                        elif sel == 1: game = Game(); state = 'play'; grab(True)
                        elif sel == 2: state = 'settings'; sel = 0; scroll = 0
                        else: state = 'menu'; sel = 0; grab(False)
                elif state in ('win', 'lose'):
                    if k == pygame.K_r: game = Game(); state = 'play'; grab(True)
                    if k in (pygame.K_ESCAPE, pygame.K_RETURN): state = 'menu'; sel = 0; grab(False)
            if e.type == pygame.MOUSEBUTTONDOWN:
                if state == 'play' and game and game.puzzle:
                    r = game.puzzle.click(e.pos)
                    if r == 'fail':
                        game.noise_at(game.px, game.py, 1.4); game.flash("Ошибка! Убийца услышал")
                    elif r == 'done':
                        g = game.pgen; g['stage'] += 1; game.puzzle = None; game.pgen = None; grab(True)
                        if g['stage'] >= PUZZLES_PER_GEN: g['done'] = True; game.gen_ok()
                        else: game.flash("Пазл решён %d/%d" % (g['stage'], PUZZLES_PER_GEN))
                elif state in ('menu', 'roster', 'shop', 'inv', 'pause', 'settings'):
                    for (rect, act, arg) in mbtns:
                        if rect.collidepoint(e.pos):
                            if act == 'goto': state = arg; sel = 0; scroll = 0
                            elif act == 'start': state = 'start'
                            elif act == 'quit': save(SAVEDATA); pygame.quit(); sys.exit()
                            elif act == 'pick_char':
                                if arg in SAVEDATA['chars']:
                                    SAVEDATA['char'] = arg; save(SAVEDATA); msg, msgt = "Персонаж выбран", 2
                                else: msg, msgt = "Персонаж не куплен — загляни в магазин", 2.5
                            elif act == 'buy_char':
                                c = next(x for x in SURV if x['id'] == arg)
                                if arg in SAVEDATA['chars']: msg, msgt = "Уже куплено", 1.5
                                elif SAVEDATA['coins'] >= c['cost']:
                                    SAVEDATA['coins'] -= c['cost']; SAVEDATA['chars'].append(arg)
                                    save(SAVEDATA); msg, msgt = "Куплен "+c['name'], 2
                                else: msg, msgt = "Не хватает монет", 2
                            elif act == 'buy_killer':
                                c = next(x for x in KILLERS if x['id'] == arg)
                                if arg in SAVEDATA['killers']:
                                    ST['killer'] = arg; save(SAVEDATA); msg, msgt = "Выбран "+c['name'], 2
                                elif SAVEDATA['coins'] >= c['cost']:
                                    SAVEDATA['coins'] -= c['cost']; SAVEDATA['killers'].append(arg)
                                    save(SAVEDATA); msg, msgt = "Разблокирован "+c['name'], 2
                                else: msg, msgt = "Не хватает монет", 2
                            elif act == 'buy_item':
                                it = ITEMS[arg]
                                if SAVEDATA['coins'] >= it['cost']:
                                    SAVEDATA['coins'] -= it['cost']
                                    if it['t'] == 'use':
                                        SAVEDATA['items'][arg] = SAVEDATA['items'].get(arg, 0)+1
                                    else:
                                        if arg in SAVEDATA['gear']: msg, msgt = "Уже есть", 1.5
                                        else: SAVEDATA['gear'].append(arg)
                                    save(SAVEDATA); msg, msgt = "Куплено: "+it['n'], 2
                                else: msg, msgt = "Не хватает монет", 2
                            elif act == 'equip':
                                eq = SAVEDATA['equip']
                                if arg in eq: eq.remove(arg)
                                elif len(eq) < 3: eq.append(arg)
                                else: msg, msgt = "Максимум 3 быстрых слота", 2
                                save(SAVEDATA)
                            elif act == 'resume': state = 'play'; grab(not bool(game.puzzle))
                            elif act == 'restart': game = Game(); state = 'play'; grab(True)
            if e.type == pygame.MOUSEMOTION and state == 'play' and grabbed and game and not game.puzzle:
                dx, dy = e.rel
                game.tyaw += dx*0.0026*ST['sens']
                inv = -1 if ST['invert'] else 1
                game.tpitch = max(-170, min(170, game.tpitch - dy*0.95*ST['sens']*inv))

        if state == 'start':
            game = Game(); state = 'play'; grab(True)

        keys = pygame.key.get_pressed()
        if state == 'play' and game:
            game.update(dt, keys, grabbed)
            if game.state == 'win': state = 'win'; grab(False)
            elif game.state == 'lose': state = 'lose'; grab(False)
        if msgt > 0: msgt -= dt

        # ---------------- DRAW ----------------
        mbtns = []
        if game and state in ('play', 'pause', 'win', 'lose'):
            fr = game.render()
            pygame.transform.scale(fr, (W, H), screen)
            game.hud(screen)
        else:
            screen.fill((10, 11, 16))

        if state == 'menu':
            bg_menu(screen, "F O R S A K E N   3D", "открытая карта • магазин • ростер • инвентарь")
            names = ["ИГРАТЬ", "РОСТЕР / ПЕРСОНАЖ", "МАГАЗИН", "ИНВЕНТАРЬ", "НАСТРОЙКИ", "ВЫХОД"]
            acts = ['start', 'roster', 'shop', 'inv', 'settings', 'quit']
            for i, nm in enumerate(names):
                b = Btn(W//2-190, 150+i*62, 380, 52, nm)
                b.draw(screen, i == sel)
                mbtns.append((b.r, 'goto' if acts[i] not in ('start', 'quit') else acts[i], acts[i]))
            ch = next(c for c in SURV if c['id'] == SAVEDATA['char'])
            kk = next(c for c in KILLERS if c['id'] == ST['killer'])
            rr(screen, (18, 20, 28, 220), (24, H-118, 380, 96), 10)
            txt(screen, "Монеты: %d" % SAVEDATA['coins'], F24, (255, 220, 120), 38, H-110)
            txt(screen, "Персонаж: %s   Убийца: %s" % (ch['name'], kk['name']), F15, (200, 206, 216), 38, H-78)
            txt(screen, "Матчей: %d   Побед: %d   Генераторов: %d" %
                (SAVEDATA['stats']['games'], SAVEDATA['stats']['wins'], SAVEDATA['stats']['gens']),
                F15, (170, 178, 190), 38, H-56)
            txt(screen, "WASD движение • Shift бег • Space прыжок • V вид • E взлом • Q/F абилки • 1-3 предметы",
                F13, (150, 158, 172), W//2, H-30, True)
        elif state == 'roster':
            bg_menu(screen, "РОСТЕР", "клик — выбрать (нужно купить в магазине) • ESC — назад")
            for i, c in enumerate(SURV):
                x = 40+(i % 3)*(W//3-20); y = 120+(i//3)*182
                owned = c['id'] in SAVEDATA['chars']
                cur = SAVEDATA['char'] == c['id']
                r = pygame.Rect(x, y, W//3-46, 168)
                rr(screen, (26, 30, 40) if owned else (20, 20, 24), r, 10)
                rr(screen, (255, 215, 120) if cur else ((90, 180, 120) if owned else (70, 60, 60)), r, 10, 2)
                spr = pygame.transform.scale(char_frames(c['col'], c['style'])[1], (58, 92))
                if not owned: spr.fill((70, 70, 70), special_flags=pygame.BLEND_RGB_MULT)
                screen.blit(spr, (r.x+10, r.y+34))
                txt(screen, c['name'], F20, (255, 230, 150) if owned else (150, 150, 150), r.x+12, r.y+8)
                txt(screen, "HP %d   Скорость %.2f" % (c['hp'], c['spd']), F13, (200, 205, 214), r.x+78, r.y+38)
                words = c['passive'].split(); line = ""; yy = r.y+58
                for w in words:
                    if len(line+w) > 26:
                        txt(screen, line, F11_, (170, 210, 240), r.x+78, yy); yy += 14; line = ""
                    line += w+" "
                txt(screen, line, F11_, (170, 210, 240), r.x+78, yy)
                for j, ab in enumerate(c['ab']):
                    txt(screen, "[%s] %s" % (["Q", "F"][j], AB[ab]['n']), F13, (150, 245, 180), r.x+12, r.bottom-42+j*18)
                if not owned:
                    txt(screen, "ЗАКРЫТО • %d монет" % c['cost'], F13, (240, 130, 120), r.right-140, r.y+10)
                mbtns.append((r, 'pick_char', c['id']))
        elif state == 'shop':
            bg_menu(screen, "МАГАЗИН", "← → вкладки • клик — купить • ESC — назад")
            txt(screen, "Монеты: %d" % SAVEDATA['coins'], F24, (255, 220, 120), W-260, 40)
            tabs = ["ПЕРСОНАЖИ", "УБИЙЦЫ", "ПРЕДМЕТЫ"]
            for i, t in enumerate(tabs):
                r = pygame.Rect(60+i*200, 108, 180, 34)
                rr(screen, (52, 60, 78) if i == shop_tab else (26, 28, 36), r, 8)
                rr(screen, (245, 205, 110) if i == shop_tab else (66, 70, 82), r, 8, 2)
                txt(screen, t, F17, (240, 240, 245), r.centerx, r.y+8, True)
                mbtns.append((r, 'noop', None))
                if r.collidepoint(mouse) and pygame.mouse.get_pressed()[0]: shop_tab = i
            if shop_tab == 0:
                for i, c in enumerate(SURV):
                    r = pygame.Rect(60+(i % 2)*(W//2-40), 165+(i//2)*76, W//2-110, 66)
                    own = c['id'] in SAVEDATA['chars']
                    rr(screen, (24, 28, 36), r, 9); rr(screen, (90, 190, 130) if own else (110, 120, 140), r, 9, 2)
                    txt(screen, c['name'], F20, (255, 230, 150), r.x+12, r.y+8)
                    txt(screen, c['passive'][:52], F11_, (175, 185, 200), r.x+12, r.y+34)
                    txt(screen, "КУПЛЕНО" if own else "%d ¢" % c['cost'], F17,
                        (130, 240, 150) if own else (255, 210, 120), r.right-110, r.y+22)
                    mbtns.append((r, 'buy_char', c['id']))
            elif shop_tab == 1:
                for i, c in enumerate(KILLERS):
                    r = pygame.Rect(60+(i % 2)*(W//2-40), 165+(i//2)*92, W//2-110, 82)
                    own = c['id'] in SAVEDATA['killers']; cur = ST['killer'] == c['id']
                    rr(screen, (26, 22, 26), r, 9)
                    rr(screen, (255, 200, 110) if cur else ((190, 90, 90) if own else (90, 80, 90)), r, 9, 2)
                    txt(screen, c['name'], F20, (255, 160, 150), r.x+12, r.y+8)
                    txt(screen, "Ходьба %.2f  Погоня %.2f  Урон %d" % (c['walk'], c['chase'], c['dmg']),
                        F13, (200, 200, 210), r.x+12, r.y+32)
                    txt(screen, c['ab'], F11_, (180, 200, 230), r.x+12, r.y+52)
                    txt(screen, "ВЫБРАН" if cur else ("ЕСТЬ" if own else "%d ¢" % c['cost']), F17,
                        (255, 220, 140), r.right-100, r.y+30)
                    mbtns.append((r, 'buy_killer', c['id']))
            else:
                for i, (k, it) in enumerate(ITEMS.items()):
                    r = pygame.Rect(60+(i % 2)*(W//2-40), 165+(i//2)*72, W//2-110, 62)
                    have = SAVEDATA['items'].get(k, 0) if it['t'] == 'use' else (k in SAVEDATA['gear'])
                    rr(screen, (24, 28, 36), r, 9)
                    rr(screen, (120, 190, 240) if it['t'] == 'gear' else (110, 120, 140), r, 9, 2)
                    txt(screen, it['n'], F17, (255, 232, 160), r.x+12, r.y+6)
                    txt(screen, it['d'], F11_, (175, 185, 200), r.x+12, r.y+28)
                    lbl = ("ЕСТЬ" if have else "%d ¢" % it['cost']) if it['t'] == 'gear' else \
                          ("%d ¢  (x%d)" % (it['cost'], have))
                    txt(screen, lbl, F15, (255, 210, 120), r.right-130, r.y+22)
                    mbtns.append((r, 'buy_item', k))
        elif state == 'inv':
            bg_menu(screen, "ИНВЕНТАРЬ", "клик по расходнику — в быстрый слот (макс 3) • ESC назад")
            txt(screen, "Монеты: %d" % SAVEDATA['coins'], F20, (255, 220, 120), W-240, 46)
            txt(screen, "РАСХОДНИКИ", F20, (200, 220, 255), 60, 120)
            i = 0
            for k, cnt in SAVEDATA['items'].items():
                if cnt <= 0: continue
                r = pygame.Rect(60, 155+i*58, 460, 50)
                eq = k in SAVEDATA['equip']
                rr(screen, (26, 30, 40), r, 9); rr(screen, (245, 205, 110) if eq else (90, 100, 120), r, 9, 2)
                txt(screen, "%s  x%d" % (ITEMS[k]['n'], cnt), F17, (240, 240, 246), r.x+12, r.y+6)
                txt(screen, ITEMS[k]['d'], F11_, (170, 180, 195), r.x+12, r.y+28)
                if eq: txt(screen, "СЛОТ %d" % (SAVEDATA['equip'].index(k)+1), F15, (255, 220, 130), r.right-90, r.y+16)
                mbtns.append((r, 'equip', k)); i += 1
            if i == 0: txt(screen, "Пусто — купи расходники в магазине", F15, (160, 165, 178), 60, 160)
            txt(screen, "СНАРЯЖЕНИЕ (пассивно)", F20, (200, 255, 220), W//2+40, 120)
            for j, k in enumerate(SAVEDATA['gear']):
                r = pygame.Rect(W//2+40, 155+j*58, 460, 50)
                rr(screen, (22, 32, 30), r, 9); rr(screen, (110, 200, 150), r, 9, 2)
                txt(screen, ITEMS[k]['n'], F17, (200, 255, 220), r.x+12, r.y+6)
                txt(screen, ITEMS[k]['d'], F11_, (170, 195, 185), r.x+12, r.y+28)
            if not SAVEDATA['gear']:
                txt(screen, "Нет снаряжения", F15, (160, 165, 178), W//2+40, 160)
        elif state == 'settings':
            draw_settings(screen, sel, scroll)
        elif state == 'pause':
            ov = pygame.Surface((W, H), pygame.SRCALPHA); ov.fill((0, 0, 0, 200)); screen.blit(ov, (0, 0))
            txt(screen, "ПАУЗА", F44, (235, 70, 70), W//2, 100, True)
            for i, nm in enumerate(["ПРОДОЛЖИТЬ", "ЗАНОВО", "НАСТРОЙКИ", "В МЕНЮ"]):
                b = Btn(W//2-170, 200+i*66, 340, 52, nm)
                b.draw(screen, i == sel)
                mbtns.append((b.r, ['resume', 'restart', 'goto', 'goto'][i],
                              ['', '', 'settings', 'menu'][i]))
        elif state in ('win', 'lose'):
            ov = pygame.Surface((W, H), pygame.SRCALPHA); ov.fill((0, 0, 0, 195)); screen.blit(ov, (0, 0))
            win = state == 'win'
            txt(screen, "ТЫ СБЕЖАЛ!" if win else "ТЫ ПОЙМАН", F44,
                (120, 255, 160) if win else (255, 85, 85), W//2, 130, True)
            txt(screen, "Генераторов: %d/%d    Время: %ds    Поднято: %d    Сбежало ботов: %d" %
                (game.gdone(), len(game.gens), int(game.time), game.revived, game.escaped),
                F20, (225, 228, 235), W//2, 210, True)
            txt(screen, "Награда: +%d монет   (всего %d)" % (game.reward, SAVEDATA['coins']),
                F24, (255, 220, 130), W//2, 254, True)
            txt(screen, "[R] — заново      [ESC] — в меню", F17, (185, 190, 200), W//2, 310, True)
        if msgt > 0:
            t = F20.render(msg, True, (255, 230, 150))
            rr(screen, (0, 0, 0, 190), (W//2-t.get_width()//2-14, H-70, t.get_width()+28, 32), 8)
            screen.blit(t, (W//2-t.get_width()//2, H-64))
        pygame.display.flip()

if __name__ == "__main__":
    main()
