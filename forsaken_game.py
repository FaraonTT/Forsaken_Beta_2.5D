# -*- coding: utf-8 -*-
"""
FORSAKEN 3D v4.0
Режимы: за выжившего и за убийцу | шкафы | скины | раунд 4:00 | без выходов
F11 фулскрин | V вид | Space прыжок | E шкаф/генератор | Q F абилки | ЛКМ удар (убийца)
"""
import pygame, math, random, sys, json, os
from LMSManager import LMSManager, LastManTracker
LMS = LMSManager()

W, H = 1180, 720
PLANE_BASE, SHADES = 0.66, 12
PUZZLES_PER_GEN = 3            # облегчено (было 4)
ROUND_TIME = 240.0             # 4 минуты
SAVE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "forsaken_v4.json")

pygame.init()
# было:
# try: pygame.mixer.quit()
# except Exception: pass
# стало:
pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()
screen = pygame.display.set_mode((W, H), pygame.SCALED | pygame.DOUBLEBUF)
pygame.display.set_caption("FORSAKEN 3D v4.0")
clock = pygame.time.Clock()

def font(s, b=True):
    try: return pygame.font.SysFont("consolas", s, bold=b)
    except: return pygame.font.Font(None, s)
F11_, F13, F15, F17, F20, F24, F30, F44 = (font(11), font(13), font(15), font(17),
                                           font(20), font(24), font(30), font(44))
def rr(s, c, r, rad=8, w=0): pygame.draw.rect(s, c, r, w, border_radius=rad)
def txt(s, t, f, c, x, y, center=False, sh=True):
    im = f.render(t, True, c); p = (x-im.get_width()//2, y) if center else (x, y)
    if sh: s.blit(f.render(t, True, (0, 0, 0)), (p[0]+1, p[1]+1))
    s.blit(im, p); return im.get_width()

# ==================================================== МИР
MW = MH = 72
GRID = None; DECOR = []; DGRID = {}; LOCKERS = []
DK = {'tree': (2.45, .34), 'pine': (2.9, .34), 'rock': (.75, .40), 'bush': (.62, 0),
      'crate': (.8, .36), 'barrel': (.9, .30), 'lamp': (2.2, .18), 'tent': (1.4, .55),
      'grave': (.85, .28), 'hay': (.9, .42), 'grass': (.34, 0), 'flower': (.3, 0),
      'car': (1.15, .62), 'fencep': (1.1, .22), 'locker': (1.5, .40)}

def is_wall(cx, cy):
    if 0 <= cx < MW and 0 <= cy < MH: return GRID[cy][cx] == '#'
    return True
def blocked(x, y, r=.28, decor=True):
    for ox, oy in ((r, r), (-r, r), (r, -r), (-r, -r)):
        if is_wall(int(x+ox), int(y+oy)): return True
    if decor:
        cx, cy = int(x), int(y)
        for gx in (cx-1, cx, cx+1):
            for gy in (cy-1, cy, cy+1):
                for (dx, dy, dr) in DGRID.get((gx, gy), ()):
                    if (x-dx)**2+(y-dy)**2 < (dr+r*.8)**2: return True
    return False
def los(x1, y1, x2, y2):
    dx, dy = x2-x1, y2-y1; d = math.hypot(dx, dy)
    if d < .01: return True
    n = int(d*4)+1
    for i in range(1, n):
        t = i/n
        if is_wall(int(x1+dx*t), int(y1+dy*t)): return False
    return True

def gen_world(seed):
    global GRID, DECOR, DGRID, LOCKERS
    R = random.Random(seed)
    GRID = [['.']*MW for _ in range(MH)]
    for i in range(MW): GRID[0][i] = GRID[MH-1][i] = '#'
    for j in range(MH): GRID[j][0] = GRID[j][MW-1] = '#'
    builds, tries = [], 0
    while len(builds) < 16 and tries < 400:
        tries += 1
        w, h = R.randint(6, 13), R.randint(5, 11)
        x, y = R.randint(4, MW-w-5), R.randint(4, MH-h-5)
        nr = pygame.Rect(x-3, y-3, w+6, h+6)
        if any(nr.colliderect(b) for b in builds): continue
        b = pygame.Rect(x, y, w, h); builds.append(b)
        for i in range(x, x+w): GRID[y][i] = GRID[y+h-1][i] = '#'
        for j in range(y, y+h): GRID[j][x] = GRID[j][x+w-1] = '#'
        for _ in range(R.randint(2, 3)):
            s = R.randint(0, 3)
            if s == 0: GRID[y][R.randint(x+1, x+w-2)] = '.'
            elif s == 1: GRID[y+h-1][R.randint(x+1, x+w-2)] = '.'
            elif s == 2: GRID[R.randint(y+1, y+h-2)][x] = '.'
            else: GRID[R.randint(y+1, y+h-2)][x+w-1] = '.'
        if w > 9 and h > 7 and R.random() < .6:
            mx = x+w//2
            for j in range(y+1, y+h-1): GRID[j][mx] = '#'
            GRID[R.randint(y+1, y+h-2)][mx] = '.'
    for _ in range(24):
        x, y = R.randint(3, MW-12), R.randint(3, MH-12); L = R.randint(3, 8)
        if R.random() < .5:
            for i in range(L): GRID[y][x+i] = '#'
        else:
            for i in range(L): GRID[y+i][x] = '#'
    DECOR = []; DGRID = {}; LOCKERS = []
    def put(x, y, k):
        if is_wall(int(x), int(y)) or blocked(x, y, .35): return False
        DECOR.append((x, y, k)); r = DK[k][1]
        if r > 0: DGRID.setdefault((int(x), int(y)), []).append((x, y, r))
        return True
    free = [(x, y) for y in range(2, MH-2) for x in range(2, MW-2) if not is_wall(x, y)]
    R.shuffle(free); i = 0
    for kind, n in (('tree', 180), ('pine', 90), ('bush', 130), ('rock', 70), ('grass', 400),
                    ('flower', 140), ('crate', 45), ('barrel', 40), ('lamp', 34), ('tent', 16),
                    ('grave', 26), ('hay', 30), ('car', 12)):
        for _ in range(n):
            if i >= len(free): break
            cx, cy = free[i % len(free)]; i += 1
            put(cx+R.random()*.8+.1, cy+R.random()*.8+.1, kind)
    # ---- шкафы: внутри зданий и по полю ----
    placed = 0
    for b in builds:
        for _ in range(3):
            if placed >= 34: break
            x = R.randint(b.left+1, b.right-2)+.5; y = R.randint(b.top+1, b.bottom-2)+.5
            if put(x, y, 'locker'): LOCKERS.append(dict(x=x, y=y, occ=None, shake=0.0)); placed += 1
    while placed < 40 and i < len(free):
        cx, cy = free[i]; i += 1
        if put(cx+.5, cy+.5, 'locker'): LOCKERS.append(dict(x=cx+.5, y=cy+.5, occ=None, shake=0.0)); placed += 1
    for b in builds:
        for k in range(b.left-2, b.right+2, 2):
            put(k+.5, b.top-2.5, 'fencep'); put(k+.5, b.bottom+1.5, 'fencep')

# ==================================================== ТЕКСТУРЫ
def noise(s, n, a=18):
    for _ in range(n):
        x, y = random.randrange(64), random.randrange(64); c = s.get_at((x, y)); k = random.randint(-a, a)
        s.set_at((x, y), tuple(max(0, min(255, c[q]+k)) for q in range(3)))
def t_brick():
    s = pygame.Surface((64, 64)); s.fill((58, 48, 44))
    for r in range(8):
        o = 8 if r % 2 else 0
        for c in range(5): pygame.draw.rect(s, (116, 82, 68), (((c*16+o) % 64)+1, r*8+1, 14, 6))
    noise(s, 900, 22); return s
def t_wood():
    s = pygame.Surface((64, 64)); s.fill((92, 64, 40))
    for i in range(0, 64, 8):
        pygame.draw.line(s, (66, 44, 28), (0, i), (63, i)); pygame.draw.line(s, (118, 84, 52), (0, i+3), (63, i+3))
    noise(s, 500, 14); return s
def t_concrete():
    s = pygame.Surface((64, 64)); s.fill((78, 80, 84))
    for i in range(0, 64, 16):
        pygame.draw.line(s, (58, 60, 64), (0, i), (63, i)); pygame.draw.line(s, (92, 94, 98), (i, 0), (i, 63))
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
        f = 1-(0.94 if night else 0.86)*(s/(SHADES-1)); sh = t.copy(); v = int(255*f)
        sh.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
        out.append([sh.subsurface((i, 0, 1, 64)).copy() for i in range(64)])
    return out
RAW = [t_brick(), t_wood(), t_concrete(), t_metal()]
TEXSETS = {0: [shade_cols(t, False) for t in RAW], 1: [shade_cols(t, True) for t in RAW]}
def tex_for(cx, cy): return (cx*5+cy*11+(cx*cy) % 3) % 4

# ==================================================== СПРАЙТЫ ПЕРСОНАЖЕЙ
def shade_set(s, night=False):
    out = []
    for i in range(SHADES):
        f = 1-(0.90 if night else 0.82)*(i/(SHADES-1)); c = s.copy(); v = int(255*f)
        c.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT); out.append(c)
    return out
def box(s, c, r): pygame.draw.rect(s, c, r); pygame.draw.rect(s, (12, 10, 12), r, 1)

def char_frames(pal, style="none", downed=False):
    """pal = (кожа, торс, ноги); style — облик/одежда персонажа"""
    skin, shirt, pants = pal; fr = []
    for f in range(4):
        sw = [0, 5, 0, -5][f]
        s = pygame.Surface((52, 80), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 70), (12, 72, 28, 8))
        box(s, pants, (16+sw//2, 48, 9, 26)); box(s, pants, (27-sw//2, 48, 9, 26))
        box(s, shirt, (16, 20, 20, 28))
        box(s, skin, (7, 20-sw//2, 9, 26)); box(s, skin, (36, 20+sw//2, 9, 26))
        box(s, skin, (17, 3, 18, 16))
        pygame.draw.rect(s, (25, 20, 20), (21, 8, 3, 3)); pygame.draw.rect(s, (25, 20, 20), (28, 8, 3, 3))
        pygame.draw.rect(s, (25, 20, 20), (23, 14, 6, 2))
        # ---------- ВЫЖИВШИЕ ----------
        if style == 'noob':                       # жёлтая голова, синяя рубаха, зелёные штаны
            pygame.draw.rect(s, (60, 160, 70), (16, 48, 9, 26)); pygame.draw.rect(s, (60, 160, 70), (27, 48, 9, 26))
        elif style == 'guest':                    # серый Guest, тёмная кофта
            pygame.draw.rect(s, (150, 150, 158), (16, 20, 20, 10))
        elif style == 'builder':                  # каска, жилет, борода
            pygame.draw.rect(s, (245, 195, 55), (15, 1, 22, 9)); pygame.draw.rect(s, (200, 150, 30), (13, 8, 26, 3))
            pygame.draw.rect(s, (255, 140, 40), (16, 24, 20, 6))
            pygame.draw.rect(s, (60, 45, 35), (20, 15, 12, 4))
        elif style == 'twotime':                  # розовые волосы, куртка
            pygame.draw.rect(s, (240, 110, 170), (15, 1, 22, 8)); pygame.draw.rect(s, (240, 110, 170), (14, 6, 5, 12))
            pygame.draw.rect(s, (60, 30, 70), (16, 20, 6, 28)); pygame.draw.rect(s, (60, 30, 70), (30, 20, 6, 28))
        elif style == 'shed':                     # меч Linked Sword + синяя футболка
            pygame.draw.polygon(s, (215, 220, 232), [(45, 24+sw//2), (49, 0+sw//2), (43, 26+sw//2)])
            pygame.draw.rect(s, (150, 130, 60), (42, 26+sw//2, 6, 6))
            pygame.draw.rect(s, (240, 240, 240), (20, 26, 12, 6))
        elif style == 'elliot':                   # кепка, скейт за спиной
            pygame.draw.rect(s, (200, 70, 50), (15, 0, 22, 7)); pygame.draw.rect(s, (200, 70, 50), (33, 5, 10, 3))
            pygame.draw.rect(s, (90, 60, 40), (10, 22, 5, 24)); pygame.draw.circle(s, (40, 40, 44), (12, 45), 3)
        elif style == 'taph':                     # капюшон, маска, тёмная одежда
            pygame.draw.rect(s, (40, 42, 52), (14, 0, 24, 13))
            pygame.draw.rect(s, (200, 205, 215), (19, 11, 14, 5))
        elif style == 'chance':                   # цилиндр, карты, зелёный жилет
            pygame.draw.rect(s, (30, 30, 36), (17, -4, 18, 8)); pygame.draw.rect(s, (30, 30, 36), (13, 2, 26, 3))
            pygame.draw.rect(s, (240, 240, 245), (41, 22+sw//2, 6, 8))
        elif style == 'dusek':                    # плащ и посох света
            pygame.draw.polygon(s, (120, 90, 200), [(14, 20), (38, 20), (44, 56), (8, 56)])
            box(s, shirt, (16, 20, 20, 28))
            pygame.draw.rect(s, (150, 120, 80), (44, 6+sw//2, 3, 40)); pygame.draw.circle(s, (255, 240, 170), (45, 5+sw//2), 5)
        # ---------- УБИЙЦЫ ----------
        elif style == 'jason':                    # хоккейная маска, мачете, куртка
            pygame.draw.rect(s, (228, 228, 218), (16, 3, 20, 15))
            for p in ((21, 8), (28, 8), (24, 13)): pygame.draw.rect(s, (60, 40, 40), (p[0], p[1], 3, 3))
            pygame.draw.rect(s, (120, 20, 20), (17, 2, 18, 2))
            pygame.draw.polygon(s, (205, 210, 220), [(45, 22+sw//2), (51, 2+sw//2), (46, 28+sw//2)])
            pygame.draw.rect(s, (55, 45, 40), (43, 28+sw//2, 6, 7))
        elif style == 'c00l':                     # красная кожа, чёрные глаза, "666"
            pygame.draw.rect(s, (215, 45, 45), (17, 3, 18, 16))
            pygame.draw.rect(s, (0, 0, 0), (20, 8, 4, 4)); pygame.draw.rect(s, (0, 0, 0), (28, 8, 4, 4))
            pygame.draw.rect(s, (0, 0, 0), (21, 14, 10, 2))
            pygame.draw.rect(s, (20, 20, 24), (16, 20, 20, 28)); pygame.draw.rect(s, (215, 45, 45), (22, 26, 8, 3))
        elif style == '007n7':                    # капюшон, красные глаза, топор
            pygame.draw.rect(s, (26, 28, 34), (14, 0, 24, 14))
            pygame.draw.rect(s, (255, 60, 60), (21, 9, 3, 3)); pygame.draw.rect(s, (255, 60, 60), (28, 9, 3, 3))
            pygame.draw.rect(s, (90, 70, 50), (45, 8+sw//2, 3, 26))
            pygame.draw.polygon(s, (190, 195, 205), [(42, 8+sw//2), (52, 12+sw//2), (42, 18+sw//2)])
        elif style == 'johndoe':                  # глитч, светящиеся глаза, чёрный костюм
            for _ in range(10):
                y = random.randrange(0, 72)
                pygame.draw.rect(s, (0, 255, 210), (random.randrange(8, 40), y, random.randrange(3, 12), 2))
            pygame.draw.rect(s, (18, 20, 26), (16, 20, 20, 28))
            pygame.draw.rect(s, (255, 255, 255), (20, 8, 5, 5)); pygame.draw.rect(s, (255, 255, 255), (28, 8, 5, 5))
        elif style == '1x1':                      # тёмно-фиолетовый глитч, острые плечи
            pygame.draw.rect(s, (40, 14, 48), (16, 20, 20, 28))
            pygame.draw.polygon(s, (120, 40, 140), [(12, 20), (20, 20), (16, 30)])
            pygame.draw.polygon(s, (120, 40, 140), [(32, 20), (40, 20), (36, 30)])
            pygame.draw.rect(s, (200, 60, 220), (20, 8, 4, 4)); pygame.draw.rect(s, (200, 60, 220), (28, 8, 4, 4))
            for _ in range(6):
                y = random.randrange(0, 70)
                pygame.draw.rect(s, (190, 70, 220), (random.randrange(8, 40), y, random.randrange(3, 10), 2))
        # ---------- КОСМЕТИКА ----------
        elif style == 'gold':
            for r_ in ((17, 3, 18, 16), (16, 20, 20, 28)): pygame.draw.rect(s, (255, 205, 60), r_)
            pygame.draw.rect(s, (170, 130, 20), (16, 20, 20, 28), 2)
        elif style == 'neon':
            pygame.draw.rect(s, (0, 255, 200), (16, 20, 20, 28), 2); pygame.draw.rect(s, (255, 0, 190), (17, 3, 18, 16), 2)
        elif style == 'santa':
            pygame.draw.rect(s, (220, 40, 40), (15, -2, 22, 8)); pygame.draw.circle(s, (255, 255, 255), (36, 0), 4)
            pygame.draw.rect(s, (255, 255, 255), (17, 15, 18, 4))
        elif style == 'void':
            pygame.draw.rect(s, (16, 10, 26), (16, 20, 20, 28)); pygame.draw.rect(s, (16, 10, 26), (17, 3, 18, 16))
            pygame.draw.rect(s, (160, 90, 255), (20, 8, 4, 4)); pygame.draw.rect(s, (160, 90, 255), (28, 8, 4, 4))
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
        pygame.draw.rect(s, c, (16+i*10, 46, 7, 7)); pygame.draw.rect(s, (15, 15, 15), (16+i*10, 46, 7, 7), 1)
    return s

def spr_decor(k):
    if k in ('tree', 'pine'):
        s = pygame.Surface((70, 110), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 60), (22, 100, 26, 9))
        pygame.draw.rect(s, (78, 54, 32), (30, 58, 10, 46))
        if k == 'tree':
            for cx, cy, r, c in ((35, 40, 26, (40, 92, 48)), (22, 52, 18, (34, 80, 42)),
                                 (48, 52, 18, (46, 104, 54)), (35, 26, 18, (52, 116, 60))):
                pygame.draw.circle(s, c, (cx, cy), r)
        else:
            for i, wd in enumerate((32, 26, 20, 13)):
                y = 74-i*17
                pygame.draw.polygon(s, (30+i*6, 78+i*8, 44+i*4), [(35-wd, y), (35+wd, y), (35, y-26)])
        return s
    if k == 'locker':
        s = pygame.Surface((44, 78), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 70), (8, 70, 28, 8))
        box(s, (72, 92, 104), (4, 2, 36, 74))
        pygame.draw.line(s, (40, 54, 62), (22, 4), (22, 74), 2)
        for y in (16, 22, 28, 50, 56, 62):
            pygame.draw.line(s, (44, 58, 68), (8, y), (18, y), 2); pygame.draw.line(s, (44, 58, 68), (26, y), (36, y), 2)
        pygame.draw.circle(s, (220, 200, 120), (18, 40), 2); pygame.draw.circle(s, (220, 200, 120), (26, 40), 2)
        return s
    if k == 'bush':
        s = pygame.Surface((44, 30), pygame.SRCALPHA)
        for cx, cy, r in ((14, 18, 12), (28, 17, 12), (21, 12, 12)): pygame.draw.circle(s, (44, 96, 50), (cx, cy), r)
        return s
    if k == 'rock':
        s = pygame.Surface((46, 34), pygame.SRCALPHA)
        pts = [(4, 32), (12, 10), (28, 4), (42, 16), (40, 32)]
        pygame.draw.polygon(s, (110, 112, 118), pts); pygame.draw.polygon(s, (78, 80, 86), pts, 2); return s
    if k == 'crate':
        s = pygame.Surface((40, 40), pygame.SRCALPHA); box(s, (140, 100, 56), (2, 2, 36, 36))
        pygame.draw.line(s, (96, 68, 36), (2, 2), (37, 37), 3); pygame.draw.line(s, (96, 68, 36), (37, 2), (2, 37), 3); return s
    if k == 'barrel':
        s = pygame.Surface((32, 44), pygame.SRCALPHA); box(s, (150, 60, 50), (2, 4, 28, 38))
        for y in (12, 24, 34): pygame.draw.line(s, (60, 60, 66), (2, y), (29, y), 3)
        return s
    if k == 'lamp':
        s = pygame.Surface((26, 96), pygame.SRCALPHA)
        pygame.draw.rect(s, (60, 62, 70), (10, 16, 6, 78)); pygame.draw.rect(s, (52, 54, 62), (2, 6, 22, 12))
        pygame.draw.rect(s, (255, 236, 160), (5, 12, 16, 6)); return s
    if k == 'tent':
        s = pygame.Surface((70, 50), pygame.SRCALPHA)
        pygame.draw.polygon(s, (60, 110, 90), [(4, 48), (35, 4), (66, 48)])
        pygame.draw.polygon(s, (30, 60, 50), [(24, 48), (35, 18), (46, 48)]); return s
    if k == 'grave':
        s = pygame.Surface((34, 40), pygame.SRCALPHA)
        pygame.draw.rect(s, (128, 130, 136), (6, 10, 22, 30)); pygame.draw.circle(s, (128, 130, 136), (17, 11), 11)
        pygame.draw.rect(s, (90, 92, 98), (14, 16, 6, 16)); pygame.draw.rect(s, (90, 92, 98), (10, 20, 14, 5)); return s
    if k == 'hay':
        s = pygame.Surface((46, 38), pygame.SRCALPHA); pygame.draw.ellipse(s, (196, 170, 84), (2, 4, 42, 32))
        for i in range(7): pygame.draw.arc(s, (150, 128, 60), (2+i, 4, 42-2*i, 32), .6, 2.6, 1)
        return s
    if k == 'car':
        s = pygame.Surface((80, 42), pygame.SRCALPHA); box(s, (120, 50, 45), (2, 14, 76, 20))
        box(s, (110, 116, 128), (18, 2, 40, 14))
        pygame.draw.circle(s, (25, 25, 28), (18, 36), 7); pygame.draw.circle(s, (25, 25, 28), (62, 36), 7); return s
    if k == 'fencep':
        s = pygame.Surface((16, 44), pygame.SRCALPHA); box(s, (108, 78, 48), (4, 2, 8, 40))
        pygame.draw.rect(s, (128, 96, 60), (0, 12, 16, 4)); return s
    if k == 'grass':
        s = pygame.Surface((22, 16), pygame.SRCALPHA)
        for i in range(5):
            x = 2+i*4; pygame.draw.line(s, (58+random.randint(0, 30), 120, 50), (x, 15), (x+random.randint(-3, 3), 2), 2)
        return s
    s = pygame.Surface((16, 14), pygame.SRCALPHA)
    pygame.draw.line(s, (60, 130, 60), (8, 13), (8, 6), 2)
    pygame.draw.circle(s, random.choice([(240, 90, 110), (250, 220, 90), (200, 140, 240)]), (8, 5), 4); return s

# ==================================================== ДОСЬЕ / РОСТЕР
SAB = {
 'heal': dict(n="Первая помощь", cd=24, d="+45 HP себе или поднять упавшего"),
 'sprint': dict(n="Ускорение", cd=18, d="7с +40% скорости, бесконечная стамина"),
 'sword': dict(n="Linked Sword", cd=28, d="Оглушает убийцу на 2.5с и отбрасывает"),
 'rally': dict(n="Боевой клич", cd=32, d="Ускоряет всех выживших рядом"),
 'weld': dict(n="Ремкомплект", cd=30, d="Мгновенно решает один пазл генератора"),
 'wall': dict(n="Барьер", cd=26, d="Ставит препятствие на 12с"),
 'blinkd': dict(n="Теневой рывок", cd=13, d="Рывок вперёд сквозь опасность"),
 'clone': dict(n="Обманка", cd=28, d="Клон уводит убийцу"),
 'push': dict(n="Толчок", cd=24, d="Отбрасывает убийцу и замедляет"),
 'dash': dict(n="Рампа", cd=11, d="Разгон на скейте"),
 'smoke': dict(n="Дым", cd=26, d="6с невидимости"),
 'invis': dict(n="Маскировка", cd=28, d="5с невидимости и тишины"),
 'scan': dict(n="Сканер", cd=22, d="10с видно генераторы и убийцу"),
 'dice': dict(n="Кубик судьбы", cd=20, d="Случайный бонус"),
 'jack': dict(n="Джекпот", cd=38, d="+35 HP и +60 монет"),
 'ward': dict(n="Барьер света", cd=28, d="Щит от следующего удара"),
 'bless': dict(n="Благословение", cd=32, d="Лечит себя и поднимает рядом"),
 'sense': dict(n="Чутьё", cd=15, d="4с видно убийцу сквозь стены"),
}
KAB = {
 'rage': dict(n="Ярость", cd=22, d="6с +25% скорости в погоне"),
 'cleave': dict(n="Размах мачете", cd=13, d="Удар по площади в 3 метра"),
 'pound': dict(n="Удар о землю", cd=17, d="Урон и замедление в радиусе 4"),
 'infect': dict(n="Заражение", cd=23, d="Зона: выжившие теряют стамину"),
 'trapk': dict(n="Капкан", cd=15, d="Ловушка обездвиживает на 3с"),
 'cloak': dict(n="Маскировка", cd=25, d="8с ты почти невидим"),
 'blink': dict(n="Блинк", cd=19, d="Телепорт вперёд на 8 клеток"),
 'watch': dict(n="Наблюдение", cd=23, d="10с видно всех сквозь стены"),
 'corrupt': dict(n="Коррупция", cd=21, d="Зона отката генераторов"),
 'hex': dict(n="Порча", cd=34, d="Все генераторы теряют по пазлу"),
}
SURV = [
 dict(id='noob', name="NOOB", cost=0, hp=100, spd=1.00, style='noob',
      pal=((255, 204, 66), (52, 92, 200), (60, 160, 70)),
      dossier="Вечный новичок Robloxia. Жёлтая голова, синяя рубаха, зелёные штаны. "
              "Не самый сильный, зато отлично ладит с проводкой генераторов.",
      passive="Новичок: пазл на 1 линию проще, +15% времени на взлом", ab=['heal', 'sprint']),
 dict(id='guest', name="GUEST 1337", cost=0, hp=110, spd=.98, style='guest',
      pal=((225, 205, 175), (72, 78, 92), (48, 50, 60)),
      dossier="Легендарный безымянный игрок старого Roblox. Серая невзрачная одежда, "
              "но за плечами тысячи битв — держит удар лучше прочих.",
      passive="Ветеран: первый удар за раунд наносит вдвое меньше урона", ab=['sword', 'rally']),
 dict(id='builder', name="BUILDERMAN", cost=600, hp=105, spd=.96, style='builder',
      pal=((240, 190, 150), (215, 150, 45), (60, 60, 70)),
      dossier="Строитель Robloxia: жёлтая каска, оранжевый жилет, борода и вечный набор инструментов. "
              "Разбирается в технике лучше всех на карте.",
      passive="Инженер: +8с к таймеру пазла, генераторы всегда на карте", ab=['weld', 'wall']),
 dict(id='twotime', name="TWO TIME", cost=900, hp=90, spd=1.06, style='twotime',
      pal=((235, 180, 190), (70, 40, 80), (35, 35, 45)),
      dossier="Девушка с розовыми волосами и тёмной куртке. Уже однажды не выжила — "
              "и с тех пор всегда встаёт во второй раз.",
      passive="Второй шанс: один раз за раунд встаёт с 35 HP", ab=['blinkd', 'clone']),
 dict(id='shed', name="SHEDLETSKY", cost=850, hp=125, spd=.99, style='shed',
      pal=((245, 205, 160), (52, 84, 200), (45, 45, 55)),
      dossier="Живая легенда с Linked Sword за спиной и синей футболкой. "
              "Убийцы его знают в лицо — и он их тоже.",
      passive="Легенда: +25 HP, чувствует убийцу в радиусе 12", ab=['push', 'sense']),
 dict(id='elliot', name="ELLIOT", cost=700, hp=95, spd=1.09, style='elliot',
      pal=((225, 175, 140), (200, 90, 60), (50, 50, 62)),
      dossier="Скейтер в красной кепке, с доской за спиной. Никогда не стоит на месте — "
              "чем дольше бежит, тем быстрее едет.",
      passive="Скейтер: разгон до +25% скорости при долгом беге", ab=['dash', 'smoke']),
 dict(id='taph', name="TAPH", cost=750, hp=90, spd=1.03, style='taph',
      pal=((215, 205, 205), (48, 50, 62), (32, 32, 40)),
      dossier="Тихий силуэт в тёмном капюшоне и маске. Двигается почти беззвучно, "
              "убийцы замечают её последней.",
      passive="Тень: убийца замечает на 40% меньшей дистанции", ab=['invis', 'scan']),
 dict(id='chance', name="CHANCE", cost=800, hp=100, spd=1.01, style='chance',
      pal=((250, 210, 170), (30, 130, 90), (40, 40, 48)),
      dossier="Игрок в цилиндре и зелёном жилете, с колодой карт в руке. "
              "Всё решает удача — и она чаще на его стороне.",
      passive="Удача: 25% шанс избежать удара, +25% монет за раунд", ab=['dice', 'jack']),
 dict(id='dusek', name="DUSEKKAR", cost=1000, hp=115, spd=.97, style='dusek',
      pal=((250, 230, 200), (120, 90, 190), (60, 55, 80)),
      dossier="Хранитель света в фиолетовом плаще с сияющим посохом. "
              "Пока он рядом, раны затягиваются сами.",
      passive="Свет: медленно лечит себя и союзников рядом", ab=['ward', 'bless']),
 dict(id='janedoe', name="JANE DOE", cost=950, hp=100, spd=1.04, style='glitchs',
       pal=((200, 225, 230), (30, 40, 55), (25, 30, 40)),
       dossier="Сестра-двойник John Doe: белый глитчащий силуэт с холодным взглядом. "
                         "Чувствует его присутствие раньше всех.",
       passive="Связь: всегда чувствует John Doe на карте",
       ab=['blinkd', 'scan']))
]
KILL = [
 dict(id='jason', name="JASON", cost=0, style='jason', pal=((190, 200, 180), (44, 66, 48), (36, 40, 42)),
      walk=3.20, chase=4.35, dmg=30, atk=1.25, sight=15,
      dossier="Хоккейная маска с красной полосой, тяжёлая куртка и мачете. "
              "Молчалив, неутомим и никогда не бросает след.",
      passive="Неутомимый: +урон, не сбавляет темп при погоне", ab=['rage', 'cleave']),
 dict(id='c00l', name="c00lkidd", cost=500, style='c00l', pal=((215, 45, 45), (22, 22, 28), (28, 28, 34)),
      walk=3.35, chase=4.25, dmg=24, atk=1.05, sight=14,
      dossier="Красная кожа, чёрные провалы глаз и футболка с «666». "
              "Хихикает, ломает мир вокруг и заражает всё, к чему прикоснётся.",
      passive="Заражение: рядом с ним стамина тратится быстрее", ab=['pound', 'infect']),
 dict(id='007n7', name="007n7", cost=700, style='007n7', pal=((200, 190, 180), (28, 30, 38), (24, 24, 30)),
      walk=3.30, chase=4.20, dmg=26, atk=1.15, sight=16,
      dossier="Тёмный капюшон, горящие красные глаза и топор. "
              "Охотник до мозга костей: помнит, где вас видел, дольше остальных.",
      passive="Охотник: дольше помнит последнюю позицию жертвы", ab=['trapk', 'cloak']),
 dict(id='johndoe', name="JOHN DOE", cost=900, style='johndoe', pal=((160, 200, 200), (20, 24, 32), (18, 22, 28)),
      walk=3.25, chase=4.30, dmg=26, atk=1.20, sight=18,
      dossier="Глючащий чёрный костюм и белые светящиеся глаза. Появляется там, "
              "где его не ждут, и видит дальше всех.",
      passive="Наблюдатель: самый большой радиус обнаружения", ab=['blink', 'watch']),
 dict(id='1x1', name="1x1x1x1", cost=1200, style='1x1', pal=((210, 210, 220), (40, 14, 48), (30, 20, 35)),
      walk=3.30, chase=4.28, dmg=28, atk=1.15, sight=15,
      dossier="Древний вирус в тёмно-фиолетовой оболочке с шипами на плечах. "
              "Портит всё, к чему подключается — включая генераторы.",
      passive="Порча: недочиненные генераторы медленно откатываются", ab=['corrupt', 'hex']),
 
]
# ---------------- КОСМЕТИКА ----------------
def mkskin(i, n, c, pal=None, style=None): return dict(id=i, n=n, cost=c, pal=pal, style=style)
SKINS = {c['id']: [mkskin(c['id']+'_def', "Классика", 0)] for c in SURV+KILL}
for cid, extra in {
 'noob': [("Золотой нуб", 350, (255, 220, 120), 'gold'), ("Неон", 420, (120, 255, 230), 'neon')],
 'guest': [("Guest 666", 500, (190, 60, 60), 'void'), ("Праздничный", 300, None, 'santa')],
 'builder': [("Ночная смена", 380, (90, 110, 140), None), ("Золотая каска", 520, (255, 215, 90), 'gold')],
 'twotime': [("Полночь", 400, (60, 40, 90), 'void'), ("Неон-панк", 480, (255, 80, 200), 'neon')],
 'shed': [("Тёмный клинок", 520, (40, 40, 60), 'void'), ("Золото Robloxia", 700, (255, 210, 80), 'gold')],
 'elliot': [("Стрит-стайл", 330, (60, 160, 220), None), ("Неон-скейт", 460, (0, 255, 190), 'neon')],
 'taph': [("Белая тень", 420, (225, 225, 235), None), ("Пустота", 560, (30, 18, 44), 'void')],
 'chance': [("Красный туз", 380, (200, 50, 60), None), ("Золотой куш", 640, (255, 210, 80), 'gold')],
 'dusek': [("Тёмный жрец", 560, (40, 30, 70), 'void'), ("Рассвет", 480, (255, 220, 150), None)],
 'jason': [("Кровавая маска", 450, (120, 30, 30), None), ("Ледяной", 520, (150, 200, 230), None)],
 'c00l': [("Чёрный c00l", 480, (40, 40, 48), 'void'), ("Золотой тролль", 700, (255, 205, 60), 'gold')],
 '007n7': [("Белый капюшон", 430, (210, 210, 215), None), ("Неон-охотник", 560, (0, 255, 200), 'neon')],
 'johndoe': [("Красный сбой", 520, (200, 40, 40), None), ("Пустотный", 680, (60, 20, 90), 'void')],
 '1x1': [("Зелёный вирус", 540, (40, 120, 60), None), ("Золотой вирус", 780, (255, 210, 80), 'gold')],
}.items():
    for (n, c, tint, st) in extra:
        SKINS[cid].append(mkskin(cid+'_'+n[:4].lower().replace(' ', ''), n, c, tint, st))

ITEMS = {
 'medkit': dict(n="Аптечка", cost=110, t='use', d="Восстанавливает 55 HP"),
 'energy': dict(n="Энергетик", cost=95, t='use', d="Полная стамина + 8с без расхода"),
 'smokeb': dict(n="Дымовая шашка", cost=140, t='use', d="6с невидимости"),
 'flare': dict(n="Фаер", cost=90, t='use', d="Ослепляет убийцу на 5с"),
 'trap': dict(n="Капкан", cost=160, t='use', d="Обездвиживает убийцу на 3.5с"),
 'radio': dict(n="Радио-приманка", cost=105, t='use', d="Уводит убийцу на шум"),
 'boots': dict(n="Кроссовки", cost=420, t='gear', d="+8% скорость, +30% регенерация стамины"),
 'vest': dict(n="Бронежилет", cost=460, t='gear', d="+30 к максимальному HP"),
 'toolkit': dict(n="Инструменты", cost=500, t='gear', d="-1 линия в пазле, +6с к таймеру"),
 'radar': dict(n="Сканер частот", cost=380, t='gear', d="Генераторы и убийца всегда на карте"),
 'lantern': dict(n="Фонарь", cost=270, t='gear', d="Видно дальше (меньше туман)"),
}
SLOT_KEYS = [pygame.K_q, pygame.K_f]; ITEM_KEYS = [pygame.K_1, pygame.K_2, pygame.K_3]

# ==================================================== СЕЙВ
DEF_SET = dict(diff='norm', gens=4, bots=5, sens=1.0, invert=0, smooth=6, fov=66, quality=1.0,
               third=0, bob=1, minimap=1, tips=1, tod=0, kspeed=1.0, hud=1, botkiller_shop=1)
def load():
    d = dict(coins=500, chars=['noob', 'guest'], killers=['jason'], skins=[], equipskin={},
             items={}, gear=[], equip=[], char='noob', killer='jason',
             settings=dict(DEF_SET), stats=dict(games=0, wins=0, kills=0, gens=0))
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
SD = load(); ST = SD['settings']

def look_of(ch):
    """палитра+стиль с учётом надетого скина"""
    pal, style = list(ch['pal']), ch['style']
    sid = SD['equipskin'].get(ch['id'])
    if sid:
        for sk in SKINS[ch['id']]:
            if sk['id'] == sid:
                if sk['pal']: pal[1] = sk['pal']
                if sk['style']: style = sk['style']
                break
    return tuple(pal), style

# ==================================================== ПАЗЛ (облегчён)
class Puzzle:
    PAL = [(255, 80, 80), (90, 180, 255), (120, 255, 120), (255, 220, 80), (220, 120, 255)]
    def __init__(self, n, tl):
        self.n = max(2, n); self.cols = random.sample(self.PAL, self.n)
        o = list(range(self.n))
        for _ in range(60):
            random.shuffle(o)
            if all(o[i] != i for i in range(self.n)): break
        self.order = o; self.solved = {}; self.sel = None; self.err = 0
        self.tl = tl; self.time = tl; self.fl = 0.0
    def nodes(self):
        cx, cy = W//2, H//2+20; y0 = cy-((self.n-1)*58)//2
        return ([(cx-185, y0+i*58) for i in range(self.n)], [(cx+185, y0+i*58) for i in range(self.n)])
    def click(self, p):
        L, R = self.nodes()
        for i, (x, y) in enumerate(L):
            if i in self.solved: continue
            if (p[0]-x)**2+(p[1]-y)**2 < 620: self.sel = i; return None
        if self.sel is not None:
            for j, (x, y) in enumerate(R):
                if j in self.solved.values(): continue
                if (p[0]-x)**2+(p[1]-y)**2 < 620:
                    if self.order[j] == self.sel:
                        self.solved[self.sel] = j; self.sel = None
                        return 'done' if len(self.solved) >= self.n else 'ok'
                    self.err += 1; self.sel = None; self.fl = .5; self.time = max(3, self.time-2)
                    return 'fail'
        return None
    def update(self, dt):
        self.time -= dt; self.fl = max(0, self.fl-dt)
        return 'timeout' if self.time <= 0 else None
    def draw(self, s):
        ov = pygame.Surface((W, H), pygame.SRCALPHA); ov.fill((0, 0, 0, 170)); s.blit(ov, (0, 0))
        pw, ph = 520, self.n*58+170; px, py = W//2-pw//2, H//2+20-ph//2+10
        rr(s, (20, 23, 30), (px, py, pw, ph), 14); rr(s, (210, 70, 70) if self.fl > 0 else (80, 150, 200), (px, py, pw, ph), 14, 3)
        txt(s, "ВЗЛОМ ПАНЕЛИ", F30, (235, 240, 250), W//2, py+14, True)
        txt(s, "соедини одинаковые цвета: клик слева → клик справа", F13, (170, 182, 196), W//2, py+50, True)
        L, R = self.nodes()
        for i, j in self.solved.items():
            pygame.draw.line(s, self.cols[i], L[i], R[j], 7); pygame.draw.line(s, (255, 255, 255), L[i], R[j], 1)
        if self.sel is not None: pygame.draw.line(s, self.cols[self.sel], L[self.sel], pygame.mouse.get_pos(), 3)
        for i, (x, y) in enumerate(L):
            pygame.draw.circle(s, self.cols[i], (x, y), 17)
            pygame.draw.circle(s, (255, 255, 255) if self.sel == i else (18, 18, 20), (x, y), 17, 3)
        for j, (x, y) in enumerate(R):
            pygame.draw.circle(s, self.cols[self.order[j]], (x, y), 17); pygame.draw.circle(s, (18, 18, 20), (x, y), 17, 3)
        bx, by, bw = px+34, py+ph-58, pw-68
        rr(s, (44, 46, 52), (bx, by, bw, 14), 7); f = max(0, self.time/self.tl)
        rr(s, (90, 220, 120) if f > .35 else (235, 85, 70), (bx, by, int(bw*f), 14), 7)
        txt(s, "ошибок: %d      ESC — выйти (прогресс сохранится)" % self.err, F13, (200, 205, 212), W//2, by+20, True)

# ==================================================== ИГРА
class Game:
    def __init__(self, mode):
        self.mode = mode                     # 'surv' | 'killer'
        self.RW = int(480*ST['quality']); self.RH = int(self.RW*H/W)
        self.frame = pygame.Surface((self.RW, self.RH)).convert()
        self.night = ST['tod']; self.TEX = TEXSETS[1 if self.night else 0]
        self.DEC = {k: shade_set(spr_decor(k), self.night) for k in DK}
        self.GEN = [shade_set(spr_gen(i), self.night) for i in range(PUZZLES_PER_GEN+1)]
        self.bg = self.mkbg()
        self.sch = next(c for c in SURV if c['id'] == SD['char'])
        self.kch = next(c for c in KILL if c['id'] == SD['killer'])
        spal, sst = look_of(self.sch); kpal, kst = look_of(self.kch)
        self.SSPR = [shade_set(f, self.night) for f in char_frames(spal, sst)]
        self.SDWN = [shade_set(f, self.night) for f in char_frames(spal, sst, True)]
        self.KSPR = [shade_set(f, self.night) for f in char_frames(kpal, kst)]
        # боты-выжившие: случайные (доступные) персонажи со своими скинами
        pool = [c for c in SURV]
        self.BOTCH = [random.choice(pool) for _ in range(8)]
        self.BSPR, self.BDWN = [], []
        for c in self.BOTCH:
            p, s_ = look_of(c)
            self.BSPR.append([shade_set(f, self.night) for f in char_frames(p, s_)])
            self.BDWN.append([shade_set(f, self.night) for f in char_frames(p, s_, True)])
        self.start()

    def mkbg(self):
        RW, RH = self.RW, self.RH; bg = pygame.Surface((RW, RH*3)); n = self.night
        for y in range(RH*3):
            t = (y-RH*1.5)/(RH*1.5)
            if t < 0:
                k = 1+t
                c = (int(10+22*k), int(12+26*k), int(24+40*k)) if n else (int(60+70*k), int(90+90*k), int(130+90*k))
            else:
                k = 1-t
                c = (int(12+22*k), int(16+22*k), int(12+18*k)) if n else (int(40+52*k), int(70+60*k), int(36+38*k))
            pygame.draw.line(bg, c, (0, y), (RW, y))
        if n:
            for _ in range(260): bg.set_at((random.randrange(RW), random.randrange(int(RH*1.4))), (200, 210, 235))
        return bg

    # ------------- старт раунда -------------
    def start(self):
        gen_world(random.randrange(1 << 30))
        free = [(x, y) for y in range(2, MH-2) for x in range(2, MW-2)
                if not is_wall(x, y) and not blocked(x+.5, y+.5, .35)]
        random.shuffle(free); used = []
        def far(md):
            for c in free:
                if all(math.dist(c, o) >= md for o in used): used.append(c); return c
            return random.choice(free)
        self.timer = ROUND_TIME
        self.gens = [{'x': (c := far(14))[0]+.5, 'y': c[1]+.5, 'stage': 0, 'done': False, 'reg': 0.0}
                     for _ in range(ST['gens'])]
        self.gear = SD['gear']
        # --- игрок ---
        p = far(20)
        self.px, self.py = p[0]+.5, p[1]+.5
        self.z = 0.0; self.vz = 0.0; self.grounded = True; self.vx = self.vy = 0.0
        self.yaw = random.uniform(0, 6.28); self.pitch = 0.0
        self.tyaw, self.tpitch = self.yaw, 0.0
        self.camx, self.camy, self.camd = self.px, self.py, 0.0
        self.bob = 0.0; self.anim = 0.0; self.hurt = 0.0; self.runt = 0.0
        self.hidden = None; self.stam = 100.0
        self.third = bool(ST['third'])
        if self.mode == 'surv':
            self.maxhp = self.sch['hp']+(30 if 'vest' in self.gear else 0)+(25 if self.sch['id'] == 'shed' else 0)
            self.hp = self.maxhp
            self.cds = {a: 0.0 for a in self.sch['ab']}
            self.second = (self.sch['id'] == 'twotime'); self.firsthit = True
        else:
            self.maxhp = self.hp = 999
            self.cds = {a: 0.0 for a in self.kch['ab']}
            self.patk = 0.0
        # --- ИИ-убийца ---
        kc = far(26)
        dm = {'easy': .88, 'norm': 1.0, 'hard': 1.12}[ST['diff']]
        self.ksp = ST['kspeed']*dm
        self.K = dict(x=kc[0]+.5, y=kc[1]+.5, anim=0., cd=0., state='patrol', mem=0.,
                      lx=kc[0]+.5, ly=kc[1]+.5, goal=None, stun=0., slow=0., rage=0.,
                      cloak=0., watch=0., cds={a: 6.0 for a in self.kch['ab']}, target=None)
        # --- боты-выжившие ---
        nb = ST['bots'] if self.mode == 'surv' else max(3, ST['bots'])
        self.bots = []
        for i in range(nb):
            c = far(8)
            self.bots.append(dict(x=c[0]+.5, y=c[1]+.5, hp=2, anim=0., goal=None, fear=0.,
                                  alive=True, down=False, bleed=55., idx=i % 8, boost=0.,
                                  hide=None, hidecd=0.))
        self.traps = []; self.walls = []; self.clones = []; self.zones = []
        self.fx = dict(speed=0, inf=0, invis=0, reveal=0, shield=0, silent=0, drain=0)
        self.items = dict(SD['items']); self.equip = [i for i in SD['equip'] if self.items.get(i, 0) > 0][:3]
        self.puzzle = None; self.pgen = None; self.revive = 0.0
        self.state = 'play'; self.escaped = 0; self.revived = 0; self.kills = 0; self.bonus = 0
        self.msg, self.msgt = ("Продержись 4 минуты! Генераторы дают монеты и обзор"
                               if self.mode == 'surv' else "Устрани всех выживших за 4 минуты"), 5.0
        self.hint = ""; self.mm = self.mkmm(); self.mm_on = bool(ST['minimap'])
        self.reward = 0

    def mkmm(self):
        s = pygame.Surface((MW*3, MH*3), pygame.SRCALPHA); s.fill((16, 20, 18, 165))
        for y in range(MH):
            for x in range(MW):
                if is_wall(x, y): pygame.draw.rect(s, (128, 132, 145, 235), (x*3, y*3, 3, 3))
        for (dx, dy, k) in DECOR:
            if k in ('tree', 'pine'): s.fill((40, 92, 48, 190), (int(dx*3), int(dy*3), 2, 2))
            if k == 'locker': s.fill((120, 170, 200, 220), (int(dx*3), int(dy*3), 3, 3))
        return s

    # ------------- утилиты -------------
    def gdone(self): return sum(1 for g in self.gens if g['done'])
    def alive_bots(self): return [b for b in self.bots if b['alive'] and not b['down']]
    def flash(self, t, d=3.0): self.msg, self.msgt = t, d
    def noise_at(self, x, y, p=1.0):
        k = self.K
        if self.mode == 'surv' and k['state'] != 'chase' and math.dist((k['x'], k['y']), (x, y)) < 22*p:
            k['state'] = 'search'; k['mem'] = 7.5; k['lx'], k['ly'] = x, y
    def near_gen(self):
        b, bd = None, 1.8
        for g in self.gens:
            d = math.dist((g['x'], g['y']), (self.px, self.py))
            if d < bd: bd, b = d, g
        return b
    def near_locker(self):
        b, bd = None, 1.6
        for l in LOCKERS:
            d = math.dist((l['x'], l['y']), (self.px, self.py))
            if d < bd: bd, b = d, l
        return b
    def near_down(self):
        b, bd = None, 1.6
        for x in self.bots:
            if x['alive'] and x['down']:
                d = math.dist((x['x'], x['y']), (self.px, self.py))
                if d < bd: bd, b = d, x
        return b
    def spd_mult(self):
        m = self.sch['spd']
        if 'boots' in self.gear: m *= 1.08
        if self.fx['speed'] > 0: m *= 1.40
        if self.sch['id'] == 'elliot': m *= 1+min(.25, self.runt*.05)
        return m

    # ------------- абилки выжившего -------------
    def use_ab(self, i):
        if self.state != 'play' or self.puzzle or self.hidden: return
        if self.mode == 'killer': return self.use_kab(i, self.K, player=True)
        if i >= len(self.sch['ab']): return
        a = self.sch['ab'][i]
        if self.cds[a] > 0: return
        k = self.K; ok = True
        if a == 'heal':
            d = self.near_down()
            if d: d['down'] = False; d['hp'] = 1; d['bleed'] = 55; self.revived += 1; self.flash("Выживший поднят!")
            else: self.hp = min(self.maxhp, self.hp+45); self.flash("+45 HP")
        elif a == 'sprint': self.fx['speed'] = 7; self.fx['inf'] = 7; self.flash("Ускорение!")
        elif a == 'sword':
            if math.dist((k['x'], k['y']), (self.px, self.py)) < 2.8:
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
            self.walls.append([self.px+math.cos(self.yaw)*1.4, self.py+math.sin(self.yaw)*1.4, 12.]); self.flash("Барьер")
        elif a in ('blinkd', 'dash'): self.dash(3.0 if a == 'blinkd' else 3.6); self.flash("Рывок!")
        elif a == 'clone':
            self.clones.append([self.px, self.py, self.yaw+random.uniform(-1, 1), 7.])
            self.noise_at(self.px, self.py, 2.); self.flash("Обманка!")
        elif a == 'push':
            if math.dist((k['x'], k['y']), (self.px, self.py)) < 3.2:
                self.knock(k, 3.2); k['slow'] = 3.5; self.flash("Толчок!")
            else: ok = False; self.flash("Промах")
        elif a == 'smoke': self.fx['invis'] = 6; k['state'] = 'patrol'; k['mem'] = 0; self.flash("Дым!")
        elif a == 'invis': self.fx['invis'] = 5; self.fx['silent'] = 5; self.flash("Маскировка")
        elif a == 'scan': self.fx['reveal'] = 10; self.flash("Сканер")
        elif a == 'dice':
            r = random.choice(['hp', 'spd', 'sh', 'coin'])
            if r == 'hp': self.hp = min(self.maxhp, self.hp+40); self.flash("Кубик: +40 HP")
            elif r == 'spd': self.fx['speed'] = 8; self.flash("Кубик: ускорение")
            elif r == 'sh': self.fx['shield'] = 30; self.flash("Кубик: щит")
            else: self.bonus += 45; self.flash("Кубик: +45 монет")
        elif a == 'jack': self.hp = min(self.maxhp, self.hp+35); self.bonus += 60; self.flash("ДЖЕКПОТ!")
        elif a == 'ward': self.fx['shield'] = 30; self.flash("Щит света")
        elif a == 'bless':
            self.hp = min(self.maxhp, self.hp+40)
            for b in self.bots:
                if b['alive'] and b['down'] and math.dist((b['x'], b['y']), (self.px, self.py)) < 6:
                    b['down'] = False; b['hp'] = 1; b['bleed'] = 55; self.revived += 1
            self.flash("Благословение")
        elif a == 'sense': self.fx['reveal'] = 4; self.flash("Чутьё...")
        if ok: self.cds[a] = SAB[a]['cd']

    # ------------- абилки убийцы (общие для игрока и бота) -------------
    def use_kab(self, i, k, player=False):
        ab = self.kch['ab']
        if i >= len(ab): return
        a = ab[i]
        cds = self.cds if player else k['cds']
        if cds[a] > 0: return
        kx, ky = (self.px, self.py) if player else (k['x'], k['y'])
        tx, ty = (self.px, self.py) if not player else self.aim_target()
        def near_survivors(rad):
            out = []
            if not player and math.dist((kx, ky), (self.px, self.py)) < rad and not self.hidden: out.append(None)
            for b in self.bots:
                if b['alive'] and not b['down'] and not b['hide'] and math.dist((b['x'], b['y']), (kx, ky)) < rad:
                    out.append(b)
            if player:
                out = [b for b in out if b is not None]
            return out
        if a == 'rage':
            k['rage'] = 6; self.flash("ЯРОСТЬ!" if player else "%s В ЯРОСТИ!" % self.kch['name'], 2)
        elif a == 'cleave':
            hit = near_survivors(3.0)
            for t in hit: self.hit_target(t, self.kch['dmg']*0.8)
            self.flash("Размах!" if hit else "Размах в пустоту", 1.6)
        elif a == 'pound':
            hit = near_survivors(4.0)
            for t in hit: self.hit_target(t, 16)
            self.zones.append([kx, ky, 6, 'slow']); self.flash("Удар о землю!", 2)
        elif a == 'infect':
            self.zones.append([kx, ky, 16, 'infect']); self.flash("Заражение!", 2)
        elif a == 'trapk':
            self.zones.append([kx, ky, 25, 'ktrap']); self.flash("Капкан поставлен", 2)
        elif a == 'cloak':
            k['cloak'] = 8
            if player: self.fx['invis'] = 8
            self.flash("Маскировка", 2)
        elif a == 'blink':
            dx, dy = (math.cos(self.yaw), math.sin(self.yaw)) if player else (tx-kx, ty-ky)
            d = math.hypot(dx, dy) or 1; dx, dy = dx/d, dy/d
            cx, cy = kx, ky
            for s in range(80):
                nx, ny = cx+dx*.1, cy+dy*.1
                if blocked(nx, ny, .3): break
                cx, cy = nx, ny
            if player: self.px, self.py = cx, cy
            else: k['x'], k['y'] = cx, cy
            self.flash("БЛИНК!", 2)
        elif a == 'watch':
            k['watch'] = 10
            if player: self.fx['reveal'] = 10
            self.flash("Наблюдение", 2)
        elif a == 'corrupt':
            self.zones.append([tx if not player else kx, ty if not player else ky, 12, 'corrupt'])
            self.flash("Зона коррупции!", 2)
        elif a == 'hex':
            n = 0
            for g in self.gens:
                if not g['done'] and g['stage'] > 0: g['stage'] -= 1; n += 1
            self.flash("ПОРЧА: откат %d генераторов" % n, 2.5)
        cds[a] = KAB[a]['cd']

    def aim_target(self):
        return (self.px+math.cos(self.yaw)*6, self.py+math.sin(self.yaw)*6)

    def hit_target(self, t, dmg):
        """t=None → игрок-выживший; иначе бот"""
        if t is None: self.damage(dmg); return
        t['hp'] -= 1
        if t['hp'] <= 0 and not t['down']:
            t['down'] = True; t['bleed'] = 55; t['hide'] = None
            self.kills += 1; self.flash("Выживший повержен!")
            if self.mode == 'killer': SD['stats']['kills'] += 1

    def dash(self, dist):
        dx, dy = math.cos(self.yaw), math.sin(self.yaw)
        for s in range(int(dist*10)):
            nx, ny = self.px+dx*.1, self.py+dy*.1
            if blocked(nx, ny): break
            self.px, self.py = nx, ny
    def knock(self, k, p):
        dx, dy = k['x']-self.px, k['y']-self.py; d = math.hypot(dx, dy) or 1
        for s in range(int(abs(p)*8)):
            nx, ny = k['x']+dx/d*.12*(1 if p > 0 else -1), k['y']+dy/d*.12*(1 if p > 0 else -1)
            if blocked(nx, ny, .3): break
            k['x'], k['y'] = nx, ny
    def gen_ok(self):
        self.flash("ГЕНЕРАТОР ЗАПУЩЕН  %d/%d  (+бонус)" % (self.gdone(), len(self.gens)))
        SD['stats']['gens'] += 1; self.bonus += 60; self.timer = max(0, self.timer-18)
        if self.gdone() >= len(self.gens):
            self.flash("ВСЕ ГЕНЕРАТОРЫ! СИГНАЛ ПОДАН — ПОБЕДА", 5); self.finish(True)

    # ------------- предметы -------------
    def use_item(self, i):
        if self.mode != 'surv' or i >= len(self.equip) or self.puzzle: return
        key = self.equip[i]
        if self.items.get(key, 0) <= 0: return
        k = self.K
        if key == 'medkit': self.hp = min(self.maxhp, self.hp+55); self.flash("Аптечка +55 HP")
        elif key == 'energy': self.stam = 100; self.fx['inf'] = 8; self.flash("Энергетик!")
        elif key == 'smokeb': self.fx['invis'] = 6; k['state'] = 'patrol'; k['mem'] = 0; self.flash("Дым!")
        elif key == 'flare':
            if math.dist((k['x'], k['y']), (self.px, self.py)) < 9: k['slow'] = 5; k['state'] = 'patrol'; k['mem'] = 0
            self.flash("Фаер!")
        elif key == 'trap': self.traps.append([self.px, self.py, 60.]); self.flash("Капкан")
        elif key == 'radio':
            self.noise_at(self.px+math.cos(self.yaw)*8, self.py+math.sin(self.yaw)*8, 3.); self.flash("Приманка")
        self.items[key] -= 1; SD['items'] = dict(self.items); save(SD)

    # ------------- главное обновление -------------
    def update(self, dt, keys):
        if self.state != 'play': return
        self.timer -= dt
        if self.timer <= 0:
            self.finish(self.mode == 'surv'); return
        self.hurt = max(0, self.hurt-dt*2)
        if self.msgt > 0: self.msgt -= dt
        for f in self.fx: self.fx[f] = max(0, self.fx[f]-dt)
        for a in self.cds: self.cds[a] = max(0, self.cds[a]-dt)
        for l in LOCKERS: l['shake'] = max(0, l['shake']-dt)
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
        if self.mode == 'surv' and self.sch['id'] == 'dusek': self.hp = min(self.maxhp, self.hp+1.0*dt)

        sm = min(1, dt*(3+ST['smooth']*2.2))
        self.yaw += (self.tyaw-self.yaw)*sm; self.pitch += (self.tpitch-self.pitch)*sm

        if self.puzzle:
            r = self.puzzle.update(dt)
            if r == 'timeout':
                self.flash("Время вышло"); self.noise_at(self.px, self.py, 1.4); self.puzzle = None; self.pgen = None
            elif math.dist((self.K['x'], self.K['y']), (self.px, self.py)) < 3.4 and self.mode == 'surv':
                self.puzzle = None; self.pgen = None; self.flash("Убийца рядом — взлом прерван!")

        moving = False
        if not self.puzzle and not self.hidden:
            f = (keys[pygame.K_w] or keys[pygame.K_UP])-(keys[pygame.K_s] or keys[pygame.K_DOWN])
            r = keys[pygame.K_d]-keys[pygame.K_a]
            want = (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and (f or r)
            sprint = want and (self.stam > 1 or self.fx['inf'] > 0)
            if self.mode == 'surv':
                base = (5.35 if sprint else 3.30)*self.spd_mult()
                drain = 26*(1.6 if self.fx['drain'] > 0 else 1.0)
            else:
                kb = self.kch
                base = (kb['chase'] if sprint else kb['walk'])*self.ksp*(1.25 if self.K['rage'] > 0 else 1.0)
                drain = 20
            if sprint and self.fx['inf'] <= 0: self.stam = max(0, self.stam-drain*dt); self.runt += dt
            else:
                self.stam = min(100, self.stam+15*dt*(1.3 if 'boots' in self.gear else 1.0)); self.runt = max(0, self.runt-dt*2)
            dx, dy = math.cos(self.yaw), math.sin(self.yaw); sx, sy = -dy, dx
            wx, wy = dx*f+sx*r, dy*f+sy*r; n = math.hypot(wx, wy)
            if self.grounded:
                if n > .01: wx, wy = wx/n*base, wy/n*base; moving = True
                else: wx = wy = 0
                acc = min(1, dt*14); self.vx += (wx-self.vx)*acc; self.vy += (wy-self.vy)*acc
            self.z += self.vz*dt; self.vz -= 15.5*dt
            if self.z <= 0: self.z = 0; self.vz = 0; self.grounded = True
            if abs(self.vx) > .02 or abs(self.vy) > .02:
                nx, ny = self.px+self.vx*dt, self.py+self.vy*dt
                if not blocked(nx, self.py) and not self.wblock(nx, self.py): self.px = nx
                else: self.vx *= .2
                if not blocked(self.px, ny) and not self.wblock(self.px, ny): self.py = ny
                else: self.vy *= .2
                sp = math.hypot(self.vx, self.vy); self.bob += dt*sp*2.6; self.anim += dt*sp*1.9
                if self.mode == 'surv' and sp > 4.2 and random.random() < dt*1.2: self.noise_at(self.px, self.py, .7)
            if self.mode == 'surv':
                d = self.near_down()
                if d and keys[pygame.K_e] and not moving:
                    self.revive += dt
                    if self.revive >= 3:
                        d['down'] = False; d['hp'] = 1; d['bleed'] = 55; d['fear'] = 6
                        self.revived += 1; self.revive = 0; self.flash("Выживший поднят!")
                else: self.revive = 0
            else:
                self.patk = max(0, self.patk-dt)
        # зоны
        for z in self.zones:
            d = math.dist((self.px, self.py), (z[0], z[1]))
            if self.mode == 'surv':
                if z[3] in ('slow', 'infect', 'corrupt') and d < 3.4: self.fx['drain'] = .25
                if z[3] == 'ktrap' and d < .9: z[2] = 0; self.vx = self.vy = 0; self.damage(10); self.flash("Ты в капкане!")
            if z[3] == 'corrupt':
                for g in self.gens:
                    if not g['done'] and math.dist((g['x'], g['y']), (z[0], z[1])) < 4:
                        g['reg'] += dt
                        if g['reg'] > 8: g['reg'] = 0; g['stage'] = max(0, g['stage']-1)
        if self.mode == 'surv':
            self.ai_killer(dt)
        for b in self.bots: self.ai_bot(b, dt)
        if self.kch['id'] == '1x1':
            for g in self.gens:
                if not g['done'] and g['stage'] > 0:
                    g['reg'] += dt
                    if g['reg'] > 30: g['reg'] = 0; g['stage'] -= 1
        if self.mode == 'surv':
            if self.hp <= 0:
                if self.second:
                    self.second = False; self.hp = 35; self.fx['speed'] = 5
                    self.flash("ВТОРОЙ ШАНС!"); self.knock(self.K, 2.)
                else: self.finish(False); return
        else:
            if not self.alive_bots() and not any(b['alive'] for b in self.bots):
                self.finish(True); return
            if not self.alive_bots() and all((not b['alive']) or b['down'] for b in self.bots):
                self.finish(True); return
        self.hint = self.mkhint()

    def wblock(self, x, y):
        for w in self.walls:
            if (x-w[0])**2+(y-w[1])**2 < .36: return True
        return False
    def jump(self):
        if self.grounded and not self.puzzle and not self.hidden and self.stam > 8:
            self.grounded = False; self.vz = 5.0; self.stam -= 8
    def damage(self, dmg):
        if self.mode != 'surv': return
        if self.fx['shield'] > 0: self.fx['shield'] = 0; self.flash("ЩИТ ПОГЛОТИЛ УДАР!"); return
        if self.sch['id'] == 'chance' and random.random() < .25: self.flash("УДАЧА! Мимо"); return
        if self.sch['id'] == 'guest' and self.firsthit: dmg *= .5; self.firsthit = False
        self.hp -= dmg; self.hurt = 1.; self.flash("ТЕБЯ УДАРИЛИ!", 1.6)

    # ------------- шкафы -------------
    def toggle_hide(self):
        if self.mode != 'surv' or self.puzzle: return
        if self.hidden:
            self.hidden['occ'] = None; self.hidden['shake'] = 1.2; self.hidden = None
            self.flash("Ты вышел из шкафа", 1.6); return
        l = self.near_locker()
        if l and l['occ'] is None:
            self.hidden = l; l['occ'] = 'player'; l['shake'] = 1.0
            self.px, self.py = l['x'], l['y']; self.vx = self.vy = 0
            self.flash("Ты спрятался. E — выйти", 2)
    def killer_search(self):
        """убийца-игрок открывает шкаф"""
        if self.mode != 'killer': return
        for l in LOCKERS:
            if math.dist((l['x'], l['y']), (self.px, self.py)) < 1.8 and l['occ']:
                t = l['occ']; l['occ'] = None; l['shake'] = 1.5
                if t == 'player': pass
                else:
                    t['hide'] = None; t['fear'] = 8
                    self.hit_target(t, 99); self.flash("Вытащил из шкафа!")
                return
        self.flash("Шкаф пуст", 1.2)
    def player_attack(self):
        if self.mode != 'killer' or self.patk > 0 or self.puzzle: return
        self.patk = self.kch['atk']
        best, bd = None, 1.9
        for b in self.bots:
            if not b['alive'] or b['hide']: continue
            dx, dy = b['x']-self.px, b['y']-self.py; d = math.hypot(dx, dy)
            if d < bd:
                ang = math.atan2(dy, dx)-self.yaw
                ang = (ang+math.pi) % (2*math.pi)-math.pi
                if abs(ang) < 1.1: bd, best = d, b
        if best:
            if best['down']: best['alive'] = False; self.flash("Добит!")
            else: self.hit_target(best, 99)
        else: self.flash("Промах", .8)

    # ------------- ИИ -------------
    def steer(self, e, tx, ty, sp, dt):
        dx, dy = tx-e['x'], ty-e['y']; d = math.hypot(dx, dy)
        if d < .05: return
        base = math.atan2(dy, dx)
        for off in (0, .35, -.35, .75, -.75, 1.25, -1.25, 1.9, -1.9, 2.7, -2.7):
            a = base+off; nx, ny = e['x']+math.cos(a)*sp*dt, e['y']+math.sin(a)*sp*dt
            if not blocked(nx, ny, .30): e['x'], e['y'] = nx, ny; e['anim'] += dt*sp*2.0; return
    def ksees(self, x, y, is_player):
        k = self.K; r = self.kch['sight']*(.65 if self.night else 1.0)
        if k['watch'] > 0: r *= 2.2
        if is_player:
            if self.hidden or self.fx['invis'] > 0 or self.fx['silent'] > 0: return False
            if self.sch['id'] == 'taph': r *= .60
        else: r *= .85
        return math.dist((k['x'], k['y']), (x, y)) < r and los(k['x'], k['y'], x, y)

    def ai_killer(self, dt):
        k = self.K
        for a in ('cd', 'stun', 'slow', 'rage', 'cloak', 'watch'): k[a] = max(0, k[a]-dt)
        for a in k['cds']: k['cds'][a] = max(0, k['cds'][a]-dt)
        for t in self.traps:
            if math.dist((k['x'], k['y']), (t[0], t[1])) < .85 and t[2] > 0:
                k['stun'] = 3.5; t[2] = 0; self.flash("Капкан сработал!")
        if k['stun'] > 0: return
        best, bd = None, 1e9
        if self.ksees(self.px, self.py, True):
            bd = math.dist((k['x'], k['y']), (self.px, self.py)); best = ('p', None)
        for b in self.bots:
            if b['alive'] and not b['down'] and not b['hide'] and self.ksees(b['x'], b['y'], False):
                d = math.dist((k['x'], k['y']), (b['x'], b['y']))*.9
                if d < bd: bd, best = d, ('b', b)
        for c in self.clones:
            d = math.dist((k['x'], k['y']), (c[0], c[1]))
            if d < 12 and d*.7 < bd and los(k['x'], k['y'], c[0], c[1]): bd, best = d*.7, ('c', c)
        for l in LOCKERS:
            if l['occ'] and l['shake'] > 0 and math.dist((k['x'], k['y']), (l['x'], l['y'])) < 9:
                if bd > 6: bd, best = 6, ('l', l)
        if best:
            k['target'] = best; k['state'] = 'chase'
            k['mem'] = 5.0+(3 if self.kch['id'] == '007n7' else 0)
            if best[0] == 'p': k['lx'], k['ly'] = self.px, self.py
            elif best[0] == 'b': k['lx'], k['ly'] = best[1]['x'], best[1]['y']
            elif best[0] == 'c': k['lx'], k['ly'] = best[1][0], best[1][1]
            else: k['lx'], k['ly'] = best[1]['x'], best[1]['y']
        else:
            k['mem'] -= dt
            if k['mem'] <= 0 and k['state'] != 'patrol': k['state'] = 'patrol'; k['target'] = None; k['goal'] = None
        if k['state'] in ('chase', 'search'): tx, ty = k['lx'], k['ly']
        else:
            if k['goal'] is None or math.dist((k['x'], k['y']), k['goal']) < 1.4:
                todo = [g for g in self.gens if not g['done']]
                if todo and random.random() < .55:
                    g = random.choice(todo); k['goal'] = (g['x'], g['y'])
                elif LOCKERS and random.random() < .35:
                    l = random.choice(LOCKERS); k['goal'] = (l['x'], l['y'])
                else: k['goal'] = (random.uniform(3, MW-3), random.uniform(3, MH-3))
            tx, ty = k['goal']
        sp = (self.kch['chase'] if k['state'] == 'chase' else self.kch['walk'])*self.ksp
        if k['rage'] > 0: sp *= 1.25
        if k['slow'] > 0: sp *= .5
        self.steer(k, tx, ty, sp, dt)
        # --- бот-убийца использует абилки своего персонажа ---
        pd = math.dist((k['x'], k['y']), (self.px, self.py))
        for i, a in enumerate(self.kch['ab']):
            if k['cds'][a] > 0: continue
            fire = False
            if a in ('rage', 'watch', 'cloak'): fire = (k['state'] == 'chase')
            elif a in ('cleave', 'pound'): fire = pd < 3.2
            elif a == 'infect': fire = pd < 8
            elif a == 'trapk': fire = k['state'] != 'chase' and random.random() < .5
            elif a == 'blink': fire = 5 < pd < 13 and k['state'] == 'chase'
            elif a == 'corrupt': fire = any(g['stage'] > 0 and not g['done'] and
                                            math.dist((g['x'], g['y']), (k['x'], k['y'])) < 4 for g in self.gens)
            elif a == 'hex': fire = self.gdone() >= max(1, len(self.gens)//2)
            if fire: self.use_kab(i, k, player=False); break
        # --- атака ---
        if k['cd'] <= 0:
            if (not self.hidden and self.fx['invis'] <= 0
                    and math.dist((k['x'], k['y']), (self.px, self.py)) < 1.4
                    and los(k['x'], k['y'], self.px, self.py)):
                k['cd'] = self.kch['atk']; self.damage(self.kch['dmg'])
                dxp, dyp = self.px-k['x'], self.py-k['y']; d = math.hypot(dxp, dyp) or 1
                if not blocked(self.px+dxp/d*.6, self.py+dyp/d*.6): self.px += dxp/d*.6; self.py += dyp/d*.6
                if self.puzzle: self.puzzle = None; self.pgen = None
            else:
                for b in self.bots:
                    if b['alive'] and not b['down'] and not b['hide'] and math.dist((k['x'], k['y']), (b['x'], b['y'])) < 1.25:
                        k['cd'] = self.kch['atk']*.9; self.hit_target(b, 99); break
                for l in LOCKERS:
                    if (l['occ'] and l['occ'] != 'player' and l['shake'] > 0
                            and math.dist((k['x'], k['y']), (l['x'], l['y'])) < 1.3):
                        b = l['occ']; l['occ'] = None; b['hide'] = None; b['fear'] = 8
                        k['cd'] = self.kch['atk']; self.hit_target(b, 99)
                        self.flash("Убийца вскрыл шкаф!", 2); break

    def ai_bot(self, b, dt):
        if not b['alive']: return
        b['boost'] = max(0, b['boost']-dt); b['hidecd'] = max(0, b['hidecd']-dt)
        if b['down']:
            b['bleed'] -= dt
            if b['bleed'] <= 0: b['alive'] = False
            return
        kx, ky = (self.px, self.py) if self.mode == 'killer' else (self.K['x'], self.K['y'])
        kd = math.dist((kx, ky), (b['x'], b['y']))
        if b['hide']:
            b['hide']['shake'] = max(b['hide']['shake'], .05)
            if kd > 14 or b['hidecd'] <= 0:
                if kd > 12: b['hide']['occ'] = None; b['hide'] = None; b['hidecd'] = 6
            return
        if kd < 10 and los(kx, ky, b['x'], b['y']): b['fear'] = 5
        b['fear'] = max(0, b['fear']-dt)
        if b['fear'] > 0:
            if 3 < kd < 11 and b['hidecd'] <= 0:
                for l in LOCKERS:
                    if l['occ'] is None and math.dist((l['x'], l['y']), (b['x'], b['y'])) < 4.5:
                        b['x'], b['y'] = l['x'], l['y']; l['occ'] = b; b['hide'] = l
                        l['shake'] = 1.0; b['hidecd'] = 12; return
            ax, ay = b['x']-kx, b['y']-ky; d = math.hypot(ax, ay) or 1
            self.steer(b, b['x']+ax/d*6, b['y']+ay/d*6, 4.7+b['boost'], dt)
        else:
            if b['goal'] is None or math.dist((b['x'], b['y']), b['goal']) < 1.2:
                b['goal'] = (random.uniform(3, MW-3), random.uniform(3, MH-3))
            self.steer(b, b['goal'][0], b['goal'][1], 2.1, dt)

    def finish(self, win):
        self.state = 'win' if win else 'lose'
        if self.mode == 'surv':
            base = self.gdone()*70+self.revived*45+self.bonus+int(ROUND_TIME-self.timer)//3
            if win: base += 260
            if self.sch['id'] == 'chance': base = int(base*1.25)
        else:
            base = self.kills*90+int(ROUND_TIME-self.timer)//4
            if win: base += 300
        self.reward = base; SD['coins'] += base; SD['stats']['games'] += 1
        if win: SD['stats']['wins'] += 1
        SD['items'] = dict(self.items); save(SD)

    def mkhint(self):
        if self.hidden: return "Ты в шкафу. E — выйти. Убийца может открыть его!"
        if self.mode == 'killer':
            n = len([b for b in self.bots if b['alive']])
            return "ЛКМ — удар • E — вскрыть шкаф • Q/F — абилки • Осталось жертв: %d" % n
        d = self.near_down()
        if d: return "E — поднять выжившего (%d%%)" % int(self.revive/3*100)
        g = self.near_gen()
        if g and not g['done']: return "E — взлом панели (%d/%d пазлов)" % (g['stage'], PUZZLES_PER_GEN)
        l = self.near_locker()
        if l: return "E — спрятаться в шкафу" if l['occ'] is None else "Шкаф занят"
        if math.dist((self.K['x'], self.K['y']), (self.px, self.py)) < 8:
            return "УБИЙЦА РЯДОМ! Беги за укрытия или прячься в шкаф"
        return "Продержись %d с • генераторы = монеты и −18с таймера" % int(self.timer)

    # ------------- камера/рендер -------------
    def camera(self):
        if self.hidden: return self.px, self.py, .10
        if not self.third:
            self.camx, self.camy = self.px, self.py
            return self.px, self.py, self.z+math.sin(self.bob)*.035*ST['bob']
        want = 3.0; dx, dy = -math.cos(self.yaw), -math.sin(self.yaw); dist = want; s = .15
        while s < want:
            if blocked(self.px+dx*s, self.py+dy*s, .22, decor=False): dist = max(.6, s-.25); break
            s += .15
        self.camd += (dist-self.camd)*.25
        tx, ty = self.px+dx*self.camd, self.py+dy*self.camd
        self.camx += (tx-self.camx)*.35; self.camy += (ty-self.camy)*.35
        return self.camx, self.camy, self.z+.30

    def render(self):
        RW, RH = self.RW, self.RH; fr = self.frame
        cx, cy, camz = self.camera()
        plane = PLANE_BASE*(ST['fov']/66.)
        pitch = int(self.pitch+(math.sin(self.bob)*2.2*ST['bob'] if not self.third else 0))
        fog = (0.62 if self.night else 0.42)*(0.72 if 'lantern' in self.gear else 1.0)
        fr.blit(self.bg, (0, -RH+pitch))
        dirx, diry = math.cos(self.yaw), math.sin(self.yaw)
        plx, ply = -diry*plane, dirx*plane
        zb = [1e9]*RW; TEX = self.TEX
        for x in range(RW):
            cam = 2.*x/RW-1.
            rdx, rdy = dirx+plx*cam, diry+ply*cam
            mx, my = int(cx), int(cy)
            ddx = abs(1/rdx) if rdx else 1e30; ddy = abs(1/rdy) if rdy else 1e30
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
            if perp < .02: perp = .02
            zb[x] = perp; lh = RH/perp
            if lh < 1.2: continue
            wx = (cy+perp*rdy) if side == 0 else (cx+perp*rdx)
            wx -= math.floor(wx); tx = int(wx*64)
            if (side == 0 and rdx > 0) or (side == 1 and rdy < 0): tx = 63-tx
            sh = max(0, min(SHADES-1, int(perp*fog)+(1 if side else 0)))
            yc = RH*.5+pitch+camz*RH/perp
            fr.blit(pygame.transform.scale(TEX[tex_for(mx, my)][sh][tx], (1, int(lh))), (x, int(yc-lh/2)))
        self.draw_sprites(zb, cx, cy, camz, dirx, diry, plx, ply, pitch, plane, fog)
        return fr

    def draw_sprites(self, zb, cx, cy, camz, dirx, diry, plx, ply, pitch, plane, fog):
        RW, RH = self.RW, self.RH; it = []
        vd = 34 if not self.night else 25
        for (dx, dy, k) in DECOR:
            ddx, ddy = dx-cx, dy-cy
            if ddx*ddx+ddy*ddy > vd*vd: continue
            if ddx*dirx+ddy*diry < -1.5: continue
            it.append((dx, dy, self.DEC[k], DK[k][0], 0.))
        for g in self.gens: it.append((g['x'], g['y'], self.GEN[min(g['stage'], PUZZLES_PER_GEN)], .95, 0.))
        if self.mode == 'surv':
            k = self.K
            if k['cloak'] <= 0 or math.dist((k['x'], k['y']), (self.px, self.py)) < 3:
                it.append((k['x'], k['y'], self.KSPR[int(k['anim']) % 4], 1.25, 0.))
        for b in self.bots:
            if b['alive'] and not b['hide']:
                src = self.BDWN if b['down'] else self.BSPR
                it.append((b['x'], b['y'], src[b['idx']][int(b['anim']) % 4], .75 if b['down'] else 1.14, 0.))
        for c in self.clones: it.append((c[0], c[1], self.SSPR[int(self.anim) % 4], 1.10, 0.))
        for w in self.walls: it.append((w[0], w[1], self.DEC['crate'], 1.1, 0.))
        for t in self.traps: it.append((t[0], t[1], self.DEC['rock'], .4, 0.))
        if self.third and not self.hidden:
            spr = self.KSPR if self.mode == 'killer' else self.SSPR
            it.append((self.px, self.py, spr[int(self.anim) % 4], 1.18, self.z))
        it.sort(key=lambda s: -((s[0]-cx)**2+(s[1]-cy)**2))
        inv = 1./(plx*diry-dirx*ply+1e-9); KH = (RW/(2*plane))/RH; fr = self.frame
        for sx, sy, st, hs, zs in it:
            rx, ry = sx-cx, sy-cy
            tX = inv*(diry*rx-dirx*ry); tY = inv*(-ply*rx+plx*ry)
            if tY < .25: continue
            lh = RH/tY; sph = int(lh*hs)
            if sph < 2: continue
            s0 = st[0]; spw = int(sph*(s0.get_width()/s0.get_height())*KH)
            if spw < 1 or spw > 2600: continue
            scrx = int((RW/2)*(1+tX/tY))
            bottom = RH*.5+lh*.5+pitch+(camz-zs)*RH/tY
            top = int(bottom-sph)
            shi = max(0, min(SHADES-1, int(tY*fog)))
            sc = pygame.transform.scale(st[shi], (spw, sph)); x0 = scrx-spw//2; i = 0
            while i < spw:
                px = x0+i
                if 0 <= px < RW and tY < zb[px]:
                    j = i
                    while j < spw:
                        p2 = x0+j
                        if not (0 <= p2 < RW and tY < zb[p2]): break
                        j += 1
                    fr.blit(sc, (x0+i, top), (i, 0, j-i, sph)); i = j
                else: i += 1

    # ------------- HUD -------------
    def hud(self, s):
        if self.hidden:
            ov = pygame.Surface((W, H), pygame.SRCALPHA); ov.fill((0, 0, 0, 205))
            for y in range(H//2-140, H//2+140, 26): pygame.draw.rect(ov, (0, 0, 0, 0), (W//2-260, y, 520, 12))
            s.blit(ov, (0, 0))
            txt(s, "ТЫ В ШКАФУ", F30, (200, 230, 255), W//2, 150, True)
        k = self.K
        kd = math.dist((k['x'], k['y']), (self.px, self.py)) if self.mode == 'surv' else 99
        dg = max(0., 1.-kd/10.)
        a = int(80*dg*(.6+.4*math.sin(pygame.time.get_ticks()*.007))+130*self.hurt)
        if self.fx['invis'] > 0: a = max(a, 45)
        if a > 4:
            v = pygame.Surface((W, H), pygame.SRCALPHA)
            col = (30, 130, 170, min(150, a)) if self.fx['invis'] > 0 else (160, 0, 0, min(185, a))
            pygame.draw.rect(v, col, (0, 0, W, H), 80); s.blit(v, (0, 0))
        if not self.third and not self.hidden:
            c = (255, 90, 90) if self.mode == 'killer' else (235, 235, 235)
            pygame.draw.circle(s, c, (W//2, H//2), 3, 1); pygame.draw.circle(s, c, (W//2, H//2), 1)
        if ST['hud'] == 0: return
        # ---- ТАЙМЕР сверху по центру ----
        m, sec = int(self.timer)//60, int(self.timer) % 60
        warn = self.timer < 30
        tw = 250
        rr(s, (12, 14, 20, 225), (W//2-tw//2, 6, tw, 74), 12)
        rr(s, (230, 70, 70) if warn else (80, 92, 110), (W//2-tw//2, 6, tw, 74), 12, 2)
        c = (255, 90, 90) if warn else (245, 245, 250)
        txt(s, "%d:%02d" % (m, sec), F44, c, W//2, 8, True)
        sub = ("ВЫЖИВИ ДО КОНЦА" if self.mode == 'surv' else "УСТРАНИ ВСЕХ")
        txt(s, sub, F13, (180, 190, 205), W//2, 56, True)
        pygame.draw.rect(s, (40, 42, 50), (W//2-tw//2+12, 72, tw-24, 5))
        pygame.draw.rect(s, (90, 200, 130) if not warn else (240, 90, 80),
                         (W//2-tw//2+12, 72, int((tw-24)*self.timer/ROUND_TIME), 5))
        # генераторы / жертвы
        if self.mode == 'surv':
            rr(s, (14, 16, 22, 200), (W//2-150, 86, 300, 40), 10)
            txt(s, "ГЕНЕРАТОРЫ  %d / %d" % (self.gdone(), len(self.gens)), F20, (235, 238, 245), W//2, 90, True)
            for i, g in enumerate(self.gens):
                seg = 268//len(self.gens)-4
                rr(s, (90, 240, 130) if g['done'] else (200, 70, 60), (W//2-134+i*(seg+4), 114, seg, 7), 4)
        else:
            alive = len([b for b in self.bots if b['alive'] and not b['down']])
            down = len([b for b in self.bots if b['alive'] and b['down']])
            rr(s, (24, 12, 14, 200), (W//2-150, 86, 300, 34), 10)
            txt(s, "ЖИВЫХ: %d   УПАВШИХ: %d   УБИТО: %d" % (alive, down, self.kills),
                F17, (255, 180, 170), W//2, 92, True)
        # низ-левый блок
        ch = self.sch if self.mode == 'surv' else self.kch
        rr(s, (12, 14, 20, 200), (18, H-104, 300, 86), 12)
        txt(s, ch['name'], F17, (255, 225, 150) if self.mode == 'surv' else (255, 150, 140), 30, H-100)
        txt(s, "3-е лицо" if self.third else "1-е лицо", F13, (170, 180, 195), 240, H-98)
        if self.mode == 'surv':
            rr(s, (44, 44, 50), (30, H-76, 276, 18), 9)
            rr(s, (220, 60, 60), (30, H-76, int(276*max(0, self.hp)/self.maxhp), 18), 9)
            txt(s, "HP %d/%d" % (max(0, int(self.hp)), self.maxhp), F13, (255, 255, 255), 36, H-74)
        else:
            rr(s, (44, 30, 34), (30, H-76, 276, 18), 9)
            txt(s, "УБИЙЦА — ЛКМ УДАР (%.1f)" % self.patk, F13, (255, 190, 180), 36, H-74)
        rr(s, (44, 44, 50), (30, H-52, 276, 12), 6)
        cst = (120, 220, 255) if self.fx['inf'] > 0 else (245, 205, 80)
        rr(s, cst, (30, H-52, int(276*self.stam/100), 12), 6)
        txt(s, "Монеты за раунд: +%d" % (self.bonus+self.kills*90+self.gdone()*70), F13, (185, 190, 200), 30, H-34)
        # абилки
        abl = self.sch['ab'] if self.mode == 'surv' else self.kch['ab']
        book = SAB if self.mode == 'surv' else KAB
        n = len(abl); bx = W//2-(n*92+len(self.equip)*70)//2
        for i, ab in enumerate(abl):
            r = pygame.Rect(bx+i*92, H-96, 84, 62); ready = self.cds[ab] <= 0
            rr(s, (22, 25, 32, 220), r, 10); rr(s, (110, 220, 150) if ready else (72, 74, 84), r, 10, 2)
            if not ready:
                f = self.cds[ab]/book[ab]['cd']
                ov = pygame.Surface((r.w-4, int((r.h-4)*f)), pygame.SRCALPHA); ov.fill((0, 0, 0, 175))
                s.blit(ov, (r.x+2, r.y+2))
                txt(s, "%.0f" % self.cds[ab], F20, (245, 220, 130), r.centerx, r.centery-8, True)
            txt(s, ["Q", "F"][i], F15, (255, 230, 140), r.x+6, r.y+4)
            nm = book[ab]['n']
            txt(s, nm if len(nm) < 14 else nm[:13]+".", F11_, (215, 218, 225), r.centerx, r.bottom-15, True)
        if self.mode == 'surv':
            for i, key in enumerate(self.equip):
                r = pygame.Rect(bx+n*92+i*70, H-96, 62, 62); cnt = self.items.get(key, 0)
                rr(s, (22, 25, 32, 220), r, 10); rr(s, (200, 180, 110) if cnt > 0 else (60, 62, 70), r, 10, 2)
                txt(s, str(i+1), F15, (255, 230, 140), r.x+5, r.y+3)
                txt(s, "x%d" % cnt, F15, (255, 255, 255), r.right-30, r.y+3)
                txt(s, ITEMS[key]['n'][:9], F11_, (210, 214, 222), r.centerx, r.bottom-15, True)
        if self.msgt > 0:
            im = F20.render(self.msg, True, (255, 236, 190))
            rr(s, (0, 0, 0, 150), (W//2-im.get_width()//2-14, 136, im.get_width()+28, 30), 8)
            s.blit(im, (W//2-im.get_width()//2, 141))
        if ST['tips']:
            im = F15.render(self.hint, True, (255, 246, 208))
            rr(s, (0, 0, 0, 140), (W//2-im.get_width()//2-12, H-130, im.get_width()+24, 26), 8)
            s.blit(im, (W//2-im.get_width()//2, H-127))
        ef = []
        for nm, key, c in (("НЕВИДИМОСТЬ", 'invis', (120, 220, 255)), ("УСКОРЕНИЕ", 'speed', (255, 220, 120)),
                           ("БЕСКОНЕЧНЫЙ БЕГ", 'inf', (150, 240, 255)), ("ЩИТ", 'shield', (200, 200, 255)),
                           ("ОБЗОР", 'reveal', (255, 170, 255))):
            if self.fx[key] > 0: ef.append((nm, self.fx[key], c))
        if self.mode == 'surv':
            if k['stun'] > 0: ef.append(("УБИЙЦА ОГЛУШЁН", k['stun'], (255, 120, 120)))
            if k['rage'] > 0: ef.append(("ЯРОСТЬ УБИЙЦЫ", k['rage'], (255, 90, 60)))
        for i, (nm, v, c) in enumerate(ef): txt(s, "%s  %.1f" % (nm, v), F13, c, 22, 160+i*20)
        g = self.near_gen()
        if self.mode == 'surv' and g and not g['done'] and not self.puzzle:
            rr(s, (30, 32, 38), (W//2-160, H-160, 320, 14), 7)
            rr(s, (95, 225, 130), (W//2-160, H-160, int(320*g['stage']/PUZZLES_PER_GEN), 14), 7)
        if self.revive > 0:
            rr(s, (30, 32, 38), (W//2-120, H-160, 240, 14), 7)
            rr(s, (120, 185, 255), (W//2-120, H-160, int(240*self.revive/3), 14), 7)
        if self.mm_on:
            sz = 196; mm = pygame.transform.smoothscale(self.mm, (sz, sz)); sc = sz/MW
            show = self.fx['reveal'] > 0 or 'radar' in self.gear or (self.mode == 'surv' and self.sch['id'] == 'builder')
            for gg in self.gens:
                if gg['done'] or show or math.dist((gg['x'], gg['y']), (self.px, self.py)) < 10:
                    pygame.draw.circle(mm, (80, 255, 120) if gg['done'] else (255, 90, 80),
                                       (int(gg['x']*sc), int(gg['y']*sc)), 3)
            for b in self.bots:
                if b['alive']:
                    if self.mode == 'killer' and (show or math.dist((b['x'], b['y']), (self.px, self.py)) < 18 or k['watch'] > 0):
                        pygame.draw.circle(mm, (255, 220, 120) if not b['down'] else (255, 150, 60),
                                           (int(b['x']*sc), int(b['y']*sc)), 3)
                    elif self.mode == 'surv':
                        pygame.draw.circle(mm, (255, 150, 60) if b['down'] else (110, 180, 255),
                                           (int(b['x']*sc), int(b['y']*sc)), 2)
            if self.mode == 'surv' and (kd < 12 or show):
                pygame.draw.circle(mm, (255, 50, 50), (int(k['x']*sc), int(k['y']*sc)), 3)
            pygame.draw.circle(mm, (255, 255, 255), (int(self.px*sc), int(self.py*sc)), 3)
            pygame.draw.line(mm, (255, 255, 255), (self.px*sc, self.py*sc),
                             (self.px*sc+math.cos(self.yaw)*9, self.py*sc+math.sin(self.yaw)*9), 2)
            s.blit(mm, (W-sz-16, 16)); rr(s, (80, 88, 104), (W-sz-16, 16, sz, sz), 6, 2)
            txt(s, "TAB карта • V вид • ESC пауза • F11 фулскрин", F11_, (200, 204, 212), W-sz-16, sz+22)
        if self.puzzle: self.puzzle.draw(s)

# ==================================================== МЕНЮ
def bgm(s, t, sub=""):
    s.fill((10, 11, 16))
    for i in range(0, H, 4):
        c = 12+int(18*math.sin(i*.01+pygame.time.get_ticks()*.0006))
        pygame.draw.line(s, (c, c+2, c+7), (0, i), (W, i))
    txt(s, t, F44, (228, 62, 62), W//2, 26, True)
    if sub: txt(s, sub, F17, (170, 176, 190), W//2, 80, True)

class Btn:
    def __init__(self, x, y, w, h, lab): self.r = pygame.Rect(x, y, w, h); self.lab = lab
    def draw(self, s, sel=False):
        m = self.r.collidepoint(pygame.mouse.get_pos())
        rr(s, (52, 60, 78) if (m or sel) else (30, 34, 44), self.r, 10)
        rr(s, (245, 205, 110) if (m or sel) else (70, 80, 100), self.r, 10, 2)
        txt(s, self.lab, F20, (240, 242, 248), self.r.x+16, self.r.y+self.r.h//2-11)

SETL = [
 ('diff', "Сложность", ['easy', 'norm', 'hard'], {'easy': "Лёгкая", 'norm': "Нормальная", 'hard': "Кошмар"}),
 ('gens', "Генераторов", list(range(2, 8)), None),
 ('bots', "Ботов-выживших", list(range(1, 9)), None),
 ('kspeed', "Скорость убийцы", [.85, .9, .95, 1., 1.05, 1.1, 1.2], None),
 ('sens', "Чувствительность", [round(.2+.1*i, 1) for i in range(30)], None),
 ('smooth', "Плавность камеры", list(range(0, 11)), None),
 ('invert', "Инверсия Y", [0, 1], {0: "Выкл", 1: "Вкл"}),
 ('fov', "Поле зрения", list(range(55, 106, 5)), None),
 ('quality', "Качество рендера", [.6, .8, 1., 1.2, 1.5], None),
 ('tod', "Время суток", [0, 1], {0: "День", 1: "Ночь"}),
 ('third', "Стартовый вид", [0, 1], {0: "1-е лицо", 1: "3-е лицо"}),
 ('bob', "Покачивание", [0, 1], {0: "Выкл", 1: "Вкл"}),
 ('minimap', "Миникарта", [0, 1], {0: "Выкл", 1: "Вкл"}),
 ('tips', "Подсказки", [0, 1], {0: "Выкл", 1: "Вкл"}),
 ('hud', "Интерфейс", [0, 1], {0: "Минимальный", 1: "Полный"}),
 ('botkiller_shop', "Бот-убийца с покупками", [0, 1], {0: "Только Jason", 1: "Скины и персонажи"}),
]
def adj(key, d):
    for k, n, vals, disp in SETL:
        if k == key:
            try: i = vals.index(ST[key])
            except ValueError: i = 0
            ST[key] = vals[max(0, min(len(vals)-1, i+d))]; save(SD); return

def pick_bot_killer():
    """бот-убийца берёт купленного персонажа и надетый скин"""
    if ST['botkiller_shop'] and SD['killers']:
        return random.choice(SD['killers'])
    return 'jason'

# ==================================================== MAIN
def main():
    state = 'menu'; game = None; sel = 0; scroll = 0; tab = 0
    roster_tab = 0; skin_char = SD['char']; grabbed = False
    msg, msgt = "", 0
    def grab(on):
        nonlocal grabbed
        grabbed = on; pygame.event.set_grab(on); pygame.mouse.set_visible(not on)
    grab(False); btns = []

    def launch(mode):
        nonlocal game, state
        if mode == 'surv': SD['killer'] = pick_bot_killer()
        save(SD); game = Game(mode); state = 'play'; grab(True)

    while True:
        dt = min(clock.tick(120)/1000., .05)
        for e in pygame.event.get():
            if e.type == pygame.QUIT: save(SD); pygame.quit(); sys.exit()
            if e.type == pygame.KEYDOWN:
                k = e.key
                if k == pygame.K_F11: pygame.display.toggle_fullscreen(); continue
                if state == 'menu':
                    if k in (pygame.K_DOWN, pygame.K_s): sel = (sel+1) % 7
                    if k in (pygame.K_UP, pygame.K_w): sel = (sel-1) % 7
                    if k in (pygame.K_RETURN, pygame.K_SPACE):
                        if sel == 0: launch('surv')
                        elif sel == 1: launch('killer')
                        elif sel == 2: state = 'roster'; roster_tab = 0
                        elif sel == 3: state = 'shop'; tab = 0
                        elif sel == 4: state = 'skins'; skin_char = SD['char']
                        elif sel == 5: state = 'settings'; sel = 0; scroll = 0
                        else: save(SD); pygame.quit(); sys.exit()
                    if k == pygame.K_ESCAPE: save(SD); pygame.quit(); sys.exit()
                elif state in ('roster', 'shop', 'skins'):
                    if k == pygame.K_ESCAPE: state = 'menu'; sel = 0
                    if k in (pygame.K_LEFT, pygame.K_RIGHT):
                        d = 1 if k == pygame.K_RIGHT else -1
                        if state == 'shop': tab = (tab+d) % 3
                        elif state == 'roster': roster_tab = (roster_tab+d) % 2
                        else:
                            allc = [c['id'] for c in SURV+KILL]
                            skin_char = allc[(allc.index(skin_char)+d) % len(allc)]
                elif state == 'settings':
                    if k in (pygame.K_DOWN, pygame.K_s):
                        sel = min(len(SETL)-1, sel+1)
                        if sel-scroll > 11: scroll += 1
                    if k in (pygame.K_UP, pygame.K_w):
                        sel = max(0, sel-1)
                        if sel < scroll: scroll -= 1
                    if k in (pygame.K_LEFT, pygame.K_a): adj(SETL[sel][0], -1)
                    if k in (pygame.K_RIGHT, pygame.K_d): adj(SETL[sel][0], 1)
                    if k == pygame.K_ESCAPE: state = 'menu'; sel = 5
                elif state == 'play':
                    if k == pygame.K_ESCAPE:
                        if game.puzzle: game.puzzle = None; game.pgen = None; grab(True)
                        else: state = 'pause'; sel = 0; grab(False)
                    elif k == pygame.K_TAB: game.mm_on = not game.mm_on
                    elif k == pygame.K_v and not game.puzzle:
                        game.third = not game.third; game.camd = 0
                        game.camx, game.camy = game.px, game.py
                    elif k == pygame.K_SPACE: game.jump()
                    elif k == pygame.K_e and not game.puzzle:
                        if game.mode == 'killer': game.killer_search()
                        else:
                            g = game.near_gen(); l = game.near_locker()
                            if game.hidden or (l and not g): game.toggle_hide()
                            elif g and not g['done']:
                                n = 3
                                if game.sch['id'] == 'noob': n -= 1
                                if 'toolkit' in game.gear: n -= 1
                                tl = 26+(8 if game.sch['id'] == 'builder' else 0)+(6 if 'toolkit' in game.gear else 0)
                                if game.sch['id'] == 'noob': tl *= 1.15
                                game.puzzle = Puzzle(max(2, n), tl); game.pgen = g; grab(False)
                                game.flash("Пазл %d из %d" % (g['stage']+1, PUZZLES_PER_GEN), 2.5)
                    elif k in SLOT_KEYS: game.use_ab(SLOT_KEYS.index(k))
                    elif k in ITEM_KEYS: game.use_item(ITEM_KEYS.index(k))
                elif state == 'pause':
                    if k in (pygame.K_DOWN, pygame.K_s): sel = (sel+1) % 4
                    if k in (pygame.K_UP, pygame.K_w): sel = (sel-1) % 4
                    if k == pygame.K_ESCAPE: state = 'play'; grab(not bool(game.puzzle))
                    if k in (pygame.K_RETURN, pygame.K_SPACE):
                        if sel == 0: state = 'play'; grab(not bool(game.puzzle))
                        elif sel == 1: launch(game.mode)
                        elif sel == 2: state = 'settings'; sel = 0; scroll = 0
                        else: state = 'menu'; sel = 0; grab(False)
                elif state in ('win', 'lose'):
                    if k == pygame.K_r: launch(game.mode)
                    if k in (pygame.K_ESCAPE, pygame.K_RETURN): state = 'menu'; sel = 0; grab(False)
            if e.type == pygame.MOUSEBUTTONDOWN:
                if state == 'play' and game and game.puzzle:
                    r = game.puzzle.click(e.pos)
                    if r == 'fail': game.noise_at(game.px, game.py, 1.4); game.flash("Ошибка! Шум")
                    elif r == 'done':
                        g = game.pgen; g['stage'] += 1; game.puzzle = None; game.pgen = None; grab(True)
                        if g['stage'] >= PUZZLES_PER_GEN: g['done'] = True; game.gen_ok()
                        else: game.flash("Пазл решён %d/%d" % (g['stage'], PUZZLES_PER_GEN))
                elif state == 'play' and game and e.button == 1 and grabbed:
                    game.player_attack()
                else:
                    for (rect, act, arg) in btns:
                        if rect.collidepoint(e.pos):
                            if act == 'state': state = arg; sel = 0; scroll = 0
                            elif act == 'launch': launch(arg)
                            elif act == 'quit': save(SD); pygame.quit(); sys.exit()
                            elif act == 'tab': tab = arg
                            elif act == 'rtab': roster_tab = arg
                            elif act == 'skinchar': skin_char = arg
                            elif act == 'pick_s':
                                if arg in SD['chars']: SD['char'] = arg; save(SD); msg, msgt = "Выбран персонаж", 2
                                else: msg, msgt = "Не куплено — открой магазин", 2
                            elif act == 'pick_k':
                                if arg in SD['killers']: SD['killer'] = arg; save(SD); msg, msgt = "Выбран убийца", 2
                                else: msg, msgt = "Не куплено — открой магазин", 2
                            elif act == 'buy_s':
                                c = next(x for x in SURV if x['id'] == arg)
                                if arg in SD['chars']: msg, msgt = "Уже куплено", 1.5
                                elif SD['coins'] >= c['cost']:
                                    SD['coins'] -= c['cost']; SD['chars'].append(arg); save(SD)
                                    msg, msgt = "Куплен "+c['name'], 2
                                else: msg, msgt = "Не хватает монет", 2
                            elif act == 'buy_k':
                                c = next(x for x in KILL if x['id'] == arg)
                                if arg in SD['killers']: SD['killer'] = arg; save(SD); msg, msgt = "Выбран "+c['name'], 2
                                elif SD['coins'] >= c['cost']:
                                    SD['coins'] -= c['cost']; SD['killers'].append(arg); save(SD)
                                    msg, msgt = "Разблокирован "+c['name'], 2
                                else: msg, msgt = "Не хватает монет", 2
                            elif act == 'buy_i':
                                it = ITEMS[arg]
                                if SD['coins'] >= it['cost']:
                                    SD['coins'] -= it['cost']
                                    if it['t'] == 'use': SD['items'][arg] = SD['items'].get(arg, 0)+1
                                    elif arg not in SD['gear']: SD['gear'].append(arg)
                                    save(SD); msg, msgt = "Куплено: "+it['n'], 2
                                else: msg, msgt = "Не хватает монет", 2
                            elif act == 'skin':
                                cid, sk = arg
                                if sk['cost'] == 0 or sk['id'] in SD['skins']:
                                    SD['equipskin'][cid] = sk['id']; save(SD); msg, msgt = "Скин надет", 2
                                elif SD['coins'] >= sk['cost']:
                                    SD['coins'] -= sk['cost']; SD['skins'].append(sk['id'])
                                    SD['equipskin'][cid] = sk['id']; save(SD); msg, msgt = "Куплен скин "+sk['n'], 2
                                else: msg, msgt = "Не хватает монет", 2
                            elif act == 'equip':
                                eq = SD['equip']
                                if arg in eq: eq.remove(arg)
                                elif len(eq) < 3: eq.append(arg)
                                else: msg, msgt = "Максимум 3 слота", 2
                                save(SD)
                            elif act == 'resume': state = 'play'; grab(not bool(game.puzzle))
                            elif act == 'restart': launch(game.mode)
            if e.type == pygame.MOUSEMOTION and state == 'play' and grabbed and game and not game.puzzle:
                dx, dy = e.rel
                game.tyaw += dx*.0026*ST['sens']
                inv = -1 if ST['invert'] else 1
                game.tpitch = max(-170, min(170, game.tpitch-dy*.95*ST['sens']*inv))

        keys = pygame.key.get_pressed()
        if state == 'play' and game:
            game.update(dt, keys)
            if game.state == 'win': state = 'win'; grab(False)
            elif game.state == 'lose': state = 'lose'; grab(False)
        if msgt > 0: msgt -= dt

        btns = []
        if game and state in ('play', 'pause', 'win', 'lose'):
            pygame.transform.scale(game.render(), (W, H), screen); game.hud(screen)
        else: screen.fill((10, 11, 16))

        if state == 'menu':
            bgm(screen, "F O R S A K E N   3D", "раунд 4:00 • шкафы • скины • режим убийцы")
            names = ["ИГРАТЬ ЗА ВЫЖИВШЕГО", "ИГРАТЬ ЗА УБИЙЦУ", "РОСТЕР И ДОСЬЕ",
                     "МАГАЗИН", "СКИНЫ", "НАСТРОЙКИ", "ВЫХОД"]
            for i, nm in enumerate(names):
                b = Btn(W//2-200, 126+i*56, 400, 46, nm); b.draw(screen, i == sel)
                act = ['launch', 'launch', 'state', 'state', 'state', 'state', 'quit'][i]
                arg = ['surv', 'killer', 'roster', 'shop', 'skins', 'settings', ''][i]
                btns.append((b.r, act, arg))
            sc = next(c for c in SURV if c['id'] == SD['char'])
            kc = next(c for c in KILL if c['id'] == SD['killer'])
            rr(screen, (18, 20, 28, 220), (24, H-120, 420, 98), 10)
            txt(screen, "Монеты: %d" % SD['coins'], F24, (255, 220, 120), 38, H-112)
            txt(screen, "Выживший: %s     Убийца: %s" % (sc['name'], kc['name']), F15, (200, 206, 216), 38, H-80)
            txt(screen, "Матчей %d • Побед %d • Убийств %d • Генераторов %d" %
                (SD['stats']['games'], SD['stats']['wins'], SD['stats']['kills'], SD['stats']['gens']),
                F13, (170, 178, 190), 38, H-58)
            txt(screen, "WASD • Shift бег • Space прыжок • E шкаф/панель • Q/F абилки • ЛКМ удар (убийца)",
                F13, (150, 158, 172), W//2, H-30, True)
        elif state == 'roster':
            bgm(screen, "РОСТЕР И ДОСЬЕ", "← → вкладка • клик — выбрать • ESC назад")
            for i, t in enumerate(["ВЫЖИВШИЕ", "УБИЙЦЫ"]):
                r = pygame.Rect(60+i*200, 100, 180, 32)
                rr(screen, (52, 60, 78) if i == roster_tab else (26, 28, 36), r, 8)
                rr(screen, (245, 205, 110) if i == roster_tab else (66, 70, 82), r, 8, 2)
                txt(screen, t, F17, (240, 240, 245), r.centerx, r.y+7, True); btns.append((r, 'rtab', i))
            lst = SURV if roster_tab == 0 else KILL
            for i, c in enumerate(lst):
                x = 40+(i % 3)*(W//3-16); y = 146+(i//3)*186
                own = c['id'] in (SD['chars'] if roster_tab == 0 else SD['killers'])
                cur = (SD['char'] if roster_tab == 0 else SD['killer']) == c['id']
                r = pygame.Rect(x, y, W//3-42, 172)
                rr(screen, (26, 30, 40) if own else (20, 20, 24), r, 10)
                rr(screen, (255, 215, 120) if cur else ((90, 180, 120) if own else (70, 60, 60)), r, 10, 2)
                pal, stl = look_of(c)
                sp = pygame.transform.scale(char_frames(pal, stl)[1], (60, 92))
                if not own: sp.fill((70, 70, 70), special_flags=pygame.BLEND_RGB_MULT)
                screen.blit(sp, (r.x+8, r.y+30))
                txt(screen, c['name'], F20, (255, 230, 150) if own else (150, 150, 150), r.x+10, r.y+6)
                if roster_tab == 0:
                    txt(screen, "HP %d  Скор. %.2f" % (c['hp'], c['spd']), F13, (200, 205, 214), r.x+76, r.y+32)
                else:
                    txt(screen, "Ход %.2f  Пог %.2f  Урон %d" % (c['walk'], c['chase'], c['dmg']),
                        F11_, (255, 180, 170), r.x+76, r.y+32)
                yy = r.y+50; line = ""
                for w in c['dossier'].split():
                    if len(line+w) > 30: txt(screen, line, F11_, (185, 200, 215), r.x+76, yy); yy += 13; line = ""
                    line += w+" "
                txt(screen, line, F11_, (185, 200, 215), r.x+76, yy)
                txt(screen, "Пассивка: "+c['passive'][:34], F11_, (150, 220, 255), r.x+10, r.bottom-52)
                bk = SAB if roster_tab == 0 else KAB
                for j, ab in enumerate(c['ab']):
                    txt(screen, "[%s] %s" % (["Q", "F"][j], bk[ab]['n']), F13, (150, 245, 180), r.x+10, r.bottom-36+j*17)
                if not own: txt(screen, "%d ¢" % c['cost'], F13, (240, 130, 120), r.right-70, r.y+8)
                btns.append((r, 'pick_s' if roster_tab == 0 else 'pick_k', c['id']))
        elif state == 'shop':
            bgm(screen, "МАГАЗИН", "← → вкладки • клик — купить • ESC назад")
            txt(screen, "Монеты: %d" % SD['coins'], F24, (255, 220, 120), W-260, 34)
            for i, t in enumerate(["ПЕРСОНАЖИ", "УБИЙЦЫ", "ПРЕДМЕТЫ"]):
                r = pygame.Rect(60+i*200, 100, 180, 32)
                rr(screen, (52, 60, 78) if i == tab else (26, 28, 36), r, 8)
                rr(screen, (245, 205, 110) if i == tab else (66, 70, 82), r, 8, 2)
                txt(screen, t, F17, (240, 240, 245), r.centerx, r.y+7, True); btns.append((r, 'tab', i))
            if tab == 0:
                for i, c in enumerate(SURV):
                    r = pygame.Rect(60+(i % 2)*(W//2-40), 150+(i//2)*74, W//2-110, 64)
                    own = c['id'] in SD['chars']
                    rr(screen, (24, 28, 36), r, 9); rr(screen, (90, 190, 130) if own else (110, 120, 140), r, 9, 2)
                    txt(screen, c['name'], F20, (255, 230, 150), r.x+12, r.y+6)
                    txt(screen, c['passive'][:56], F11_, (175, 185, 200), r.x+12, r.y+30)
                    txt(screen, c['dossier'][:56], F11_, (140, 150, 165), r.x+12, r.y+46)
                    txt(screen, "КУПЛЕНО" if own else "%d ¢" % c['cost'], F17,
                        (130, 240, 150) if own else (255, 210, 120), r.right-110, r.y+22)
                    btns.append((r, 'buy_s', c['id']))
            elif tab == 1:
                for i, c in enumerate(KILL):
                    r = pygame.Rect(60+(i % 2)*(W//2-40), 150+(i//2)*92, W//2-110, 82)
                    own = c['id'] in SD['killers']; cur = SD['killer'] == c['id']
                    rr(screen, (26, 22, 26), r, 9)
                    rr(screen, (255, 200, 110) if cur else ((190, 90, 90) if own else (90, 80, 90)), r, 9, 2)
                    txt(screen, c['name'], F20, (255, 160, 150), r.x+12, r.y+6)
                    txt(screen, c['dossier'][:58], F11_, (185, 190, 205), r.x+12, r.y+30)
                    txt(screen, "[Q] %s   [F] %s" % (KAB[c['ab'][0]]['n'], KAB[c['ab'][1]]['n']),
                        F11_, (255, 190, 160), r.x+12, r.y+50)
                    txt(screen, "ВЫБРАН" if cur else ("ЕСТЬ" if own else "%d ¢" % c['cost']),
                        F17, (255, 220, 140), r.right-100, r.y+30)
                    btns.append((r, 'buy_k', c['id']))
            else:
                for i, (k, it) in enumerate(ITEMS.items()):
                    r = pygame.Rect(60+(i % 2)*(W//2-40), 150+(i//2)*70, W//2-110, 60)
                    have = SD['items'].get(k, 0) if it['t'] == 'use' else (k in SD['gear'])
                    rr(screen, (24, 28, 36), r, 9)
                    rr(screen, (120, 190, 240) if it['t'] == 'gear' else (110, 120, 140), r, 9, 2)
                    txt(screen, it['n'], F17, (255, 232, 160), r.x+12, r.y+6)
                    txt(screen, it['d'], F11_, (175, 185, 200), r.x+12, r.y+28)
                    lbl = ("ЕСТЬ" if have else "%d ¢" % it['cost']) if it['t'] == 'gear' else "%d ¢ (x%d)" % (it['cost'], have)
                    txt(screen, lbl, F15, (255, 210, 120), r.right-130, r.y+20)
                    btns.append((r, 'buy_i', k))
        elif state == 'skins':
            bgm(screen, "СКИНЫ", "← → персонаж • клик — купить/надеть • ESC назад")
            txt(screen, "Монеты: %d" % SD['coins'], F20, (255, 220, 120), W-240, 40)
            allc = SURV+KILL
            ch = next(c for c in allc if c['id'] == skin_char)
            for i, c in enumerate(allc):
                r = pygame.Rect(30+i*(W-60)//len(allc), 104, (W-60)//len(allc)-6, 28)
                cur = c['id'] == skin_char
                rr(screen, (52, 60, 78) if cur else (24, 26, 34), r, 6)
                rr(screen, (245, 205, 110) if cur else (60, 64, 76), r, 6, 2)
                txt(screen, c['name'][:9], F11_, (235, 235, 240), r.centerx, r.y+7, True)
                btns.append((r, 'skinchar', c['id']))
            txt(screen, ch['name'], F30, (255, 225, 150), 60, 150)
            txt(screen, ch['dossier'][:96], F13, (180, 190, 205), 60, 186)
            for i, sk in enumerate(SKINS[ch['id']]):
                r = pygame.Rect(60+(i % 3)*(W//3-30), 220+(i//3)*180, W//3-70, 166)
                owned = sk['cost'] == 0 or sk['id'] in SD['skins']
                worn = SD['equipskin'].get(ch['id'], SKINS[ch['id']][0]['id']) == sk['id']
                rr(screen, (24, 28, 36), r, 10)
                rr(screen, (255, 215, 120) if worn else ((110, 200, 150) if owned else (100, 100, 110)), r, 10, 2)
                pal = list(ch['pal']); stl = ch['style']
                if sk['pal']: pal[1] = sk['pal']
                if sk['style']: stl = sk['style']
                sp = pygame.transform.scale(char_frames(tuple(pal), stl)[1], (64, 100))
                if not owned: sp.fill((80, 80, 80), special_flags=pygame.BLEND_RGB_MULT)
                screen.blit(sp, (r.x+12, r.y+34))
                txt(screen, sk['n'], F17, (255, 235, 170), r.x+10, r.y+8)
                txt(screen, "НАДЕТ" if worn else ("ЕСТЬ" if owned else "%d ¢" % sk['cost']),
                    F15, (140, 250, 170) if owned else (255, 200, 120), r.x+90, r.y+60)
                btns.append((r, 'skin', (ch['id'], sk)))
        elif state == 'settings':
            bgm(screen, "НАСТРОЙКИ", "← → изменить • ↑ ↓ выбор • ESC назад")
            y = 120
            for i, (key, name, vals, disp) in enumerate(SETL[scroll:scroll+13]):
                idx = i+scroll; r = pygame.Rect(W//2-340, y, 680, 36); act = idx == sel
                rr(screen, (34, 38, 50) if act else (22, 25, 33), r, 8)
                if act: rr(screen, (245, 205, 110), r, 8, 2)
                v = ST[key]; vs = disp[v] if disp else (str(v) if not isinstance(v, float) else "%.2f" % v)
                txt(screen, name, F20, (235, 238, 245), r.x+16, r.y+8)
                lab = "◀  %s  ▶" % vs
                txt(screen, lab, F20, (255, 226, 150), r.right-30-F20.size(lab)[0], r.y+8)
                y += 40
        elif state == 'pause':
            ov = pygame.Surface((W, H), pygame.SRCALPHA); ov.fill((0, 0, 0, 200)); screen.blit(ov, (0, 0))
            txt(screen, "ПАУЗА", F44, (235, 70, 70), W//2, 100, True)
            for i, nm in enumerate(["ПРОДОЛЖИТЬ", "ЗАНОВО", "НАСТРОЙКИ", "В МЕНЮ"]):
                b = Btn(W//2-170, 200+i*66, 340, 52, nm); b.draw(screen, i == sel)
                btns.append((b.r, ['resume', 'restart', 'state', 'state'][i], ['', '', 'settings', 'menu'][i]))
        elif state in ('win', 'lose'):
            ov = pygame.Surface((W, H), pygame.SRCALPHA); ov.fill((0, 0, 0, 195)); screen.blit(ov, (0, 0))
            win = state == 'win'
            if game.mode == 'surv':
                head = "ТЫ ВЫЖИЛ!" if win else "ТЫ ПОЙМАН"
                sub = "Генераторов %d/%d • Поднято %d • Продержался %ds" % (
                    game.gdone(), len(game.gens), game.revived, int(ROUND_TIME-game.timer))
            else:
                head = "ОХОТА УДАЛАСЬ!" if win else "ОНИ ВЫЖИЛИ"
                sub = "Устранено выживших: %d • Время: %ds" % (game.kills, int(ROUND_TIME-game.timer))
            txt(screen, head, F44, (120, 255, 160) if win else (255, 85, 85), W//2, 130, True)
            txt(screen, sub, F20, (225, 228, 235), W//2, 210, True)
            txt(screen, "Награда: +%d монет   (всего %d)" % (game.reward, SD['coins']), F24, (255, 220, 130), W//2, 254, True)
            txt(screen, "[R] заново      [ESC] меню", F17, (185, 190, 200), W//2, 310, True)
        if msgt > 0:
            im = F20.render(msg, True, (255, 230, 150))
            rr(screen, (0, 0, 0, 190), (W//2-im.get_width()//2-14, H-70, im.get_width()+28, 32), 8)
            screen.blit(im, (W//2-im.get_width()//2, H-64))
        pygame.display.flip()

if __name__ == "__main__":
    main()
