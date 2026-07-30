# -*- coding: utf-8 -*-
"""
LMSManager.py — менеджер тем "Last Man Standing" для FORSAKEN 3D.

Кладётся рядом с игрой. Треки лежат в папке LMS/:
    default.ogg
    007n7__c00lkidd.ogg
    shedletsky__1x1x1x1.ogg
    noob__guest666.ogg
    jane_doe__john_doe.ogg
    friend_elliot__annihilation_john_doe.ogg
    gasharpoon_john_doe.ogg
    vanity_slasher.ogg
    cupcakes_c00lkidd.ogg
    hacklord_1x1x1x1__heartbroken_shedletsky.ogg
    guard_guest1337__possessed_noli.ogg
    guard_guest1337__pestilence_1x1x1x1.ogg
    diva_1x1x1x1__ghoul_two_time.ogg
    golden_survivor.ogg

Использование:
    from LMSManager import LMSManager
    lms = LMSManager()                       # инициализация (mixer поднимется сам)
    lms.trigger(surv_id, surv_skin, kill_id, kill_skin)   # включить тему LMS
    lms.update(dt)                           # каждый кадр
    lms.stop(fade_ms=900)                    # конец раунда
    lms.draw_banner(screen, font_big, font_small)         # плашка "LAST MAN STANDING"
"""

import os, sys, math, random

try:
    import pygame
except ImportError:                                    # модуль должен импортироваться даже без pygame
    pygame = None

LMS_DIR_NAME = "LMS"


# ============================================================ ХЕЛПЕРЫ ПРАВИЛ
def _sid(x):
    """нормализация id: 'noob_gold' -> 'gold', None -> ''"""
    return (x or "").lower().strip()


def has(token, *values):
    """есть ли подстрока token в любом из значений"""
    t = token.lower()
    return any(t in _sid(v) for v in values)


class Rule:
    """
    Одно правило подбора трека.
    file      — имя файла в папке LMS
    prio      — приоритет (чем больше, тем специфичнее; побеждает максимальный)
    title     — как показать на экране
    test(ctx) — предикат: подходит ли правило текущей ситуации
    """
    __slots__ = ("file", "prio", "title", "test")

    def __init__(self, file, prio, title, test):
        self.file, self.prio, self.title, self.test = file, prio, title, test


# ctx = dict(surv=id выжившего, sskin=id его скина,
#            kill=id убийцы,    kskin=id скина убийцы,
#            gens_done=int, gens_total=int, time_left=float, hp=float)

LMS_RULES = [
    # ---------- ДУЭТЫ СКИНОВ (самый высокий приоритет) ----------
    Rule("friend_elliot__annihilation_john_doe.ogg", 100, "FRIEND ELLIOT vs ANNIHILATION JOHN DOE",
         lambda c: c['surv'] == 'elliot' and has('friend', c['sskin'])
                   and c['kill'] == 'johndoe' and has('annih', c['kskin'])),

    Rule("hacklord_1x1x1x1__heartbroken_shedletsky.ogg", 98, "HEARTBROKEN SHEDLETSKY vs HACKLORD 1x1x1x1",
         lambda c: c['surv'] == 'shed' and has('heartbroken', c['sskin'])
                   and c['kill'] == '1x1' and has('hacklord', c['kskin'])),

    Rule("guard_guest1337__possessed_noli.ogg", 97, "GUARD GUEST 1337 vs POSSESSED NOLI",
         lambda c: c['surv'] == 'guest' and has('guard', c['sskin'])
                   and (c['kill'] == 'noli' or has('noli', c['kskin']))
                   and has('possess', c['kskin'], c['kill'])),

    Rule("guard_guest1337__pestilence_1x1x1x1.ogg", 96, "GUARD GUEST 1337 vs PESTILENCE 1x1x1x1",
         lambda c: c['surv'] == 'guest' and has('guard', c['sskin'])
                   and c['kill'] == '1x1' and has('pestilence', c['kskin'])),

    Rule("diva_1x1x1x1__ghoul_two_time.ogg", 95, "GHOUL TWO TIME vs DIVA 1x1x1x1",
         lambda c: c['surv'] == 'twotime' and has('ghoul', c['sskin'])
                   and c['kill'] == '1x1' and has('diva', c['kskin'])),

    Rule("jane_doe__john_doe.ogg", 94, "JANE DOE vs JOHN DOE",
         lambda c: (c['surv'] == 'janedoe' or has('jane', c['sskin'], c['surv']))
                   and c['kill'] == 'johndoe'),

    Rule("noob__guest666.ogg", 93, "NOOB vs GUEST 666",
         lambda c: c['surv'] == 'noob'
                   and (c['kill'] == 'guest666' or has('666', c['kskin'], c['kill']))),

    Rule("shedletsky__1x1x1x1.ogg", 90, "SHEDLETSKY vs 1x1x1x1",
         lambda c: c['surv'] == 'shed' and c['kill'] == '1x1'),

    # ---------- ТЕМЫ ОТДЕЛЬНЫХ СКИНОВ УБИЙЦЫ ----------
    Rule("gasharpoon_john_doe.ogg", 80, "GAS HARPOON JOHN DOE",
         lambda c: c['kill'] == 'johndoe' and has('gasharpoon', c['kskin'])),

    Rule("cupcakes_c00lkidd.ogg", 79, "CUPCAKES c00lkidd",
         lambda c: c['kill'] == 'c00l' and has('cupcake', c['kskin'])),

    Rule("vanity_slasher.ogg", 78, "VANITY SLASHER",
         lambda c: has('vanity', c['kskin']) or has('slasher', c['kskin'], c['kill'])),

    # ---------- ТЕМА ПАРЫ УБИЙЦ ----------
    Rule("007n7__c00lkidd.ogg", 70, "007n7 & c00lkidd",
         lambda c: c['kill'] in ('007n7', 'c00l')),

    # ---------- КОСМЕТИКА ВЫЖИВШЕГО ----------
    Rule("golden_survivor.ogg", 60, "GOLDEN SURVIVOR",
         lambda c: has('gold', c['sskin'])),

    # ---------- ЗАПАСНОЙ ВАРИАНТ ----------
    Rule("default.ogg", 0, "LAST MAN STANDING", lambda c: True),
]


# ============================================================ МЕНЕДЖЕР
class LMSManager:
    def __init__(self, folder=None, volume=0.75, verbose=True):
        self.ok = False
        self.volume = volume
        self.verbose = verbose
        self.folder = folder or self._default_folder()
        self.available = {}          # имя файла -> полный путь
        self.active = False
        self.track = None
        self.title = ""
        self.banner_t = 0.0          # таймер плашки на экране
        self.pulse = 0.0
        self.last_ctx = None
        self.missing_reported = set()

        self._init_mixer()
        self._scan()

    # ---------------- инициализация ----------------
    def _default_folder(self):
        base = os.path.dirname(os.path.abspath(sys.argv[0] if sys.argv and sys.argv[0] else __file__))
        p = os.path.join(base, LMS_DIR_NAME)
        if os.path.isdir(p):
            return p
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), LMS_DIR_NAME)

    def _init_mixer(self):
        if pygame is None:
            self._log("pygame недоступен — LMS работает в тихом режиме")
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.pre_init(44100, -16, 2, 512)
                pygame.mixer.init()
            self.ok = True
        except Exception as e:
            self._log("mixer не запустился (%s) — музыка отключена" % e)
            self.ok = False

    def _scan(self):
        if not os.path.isdir(self.folder):
            self._log("папка %s не найдена — темы LMS отключены" % self.folder)
            return
        for f in os.listdir(self.folder):
            if f.lower().endswith((".ogg", ".mp3", ".wav")):
                self.available[f.lower()] = os.path.join(self.folder, f)
        self._log("найдено треков LMS: %d" % len(self.available))

    def _log(self, s):
        if self.verbose:
            print("[LMS] " + s)

    def _resolve_file(self, name):
        """ищем файл без учёта регистра и расширения"""
        n = name.lower()
        if n in self.available:
            return self.available[n]
        stem = os.path.splitext(n)[0]
        for k, v in self.available.items():
            if os.path.splitext(k)[0] == stem:
                return v
        return None

    # ---------------- подбор трека ----------------
    def resolve(self, surv, sskin, kill, kskin, **extra):
        """Возвращает (путь_к_файлу, заголовок, имя_правила) или (None, title, name)."""
        ctx = dict(surv=_sid(surv), sskin=_sid(sskin),
                   kill=_sid(kill), kskin=_sid(kskin))
        ctx.update(extra)
        best = None
        for r in sorted(LMS_RULES, key=lambda x: -x.prio):
            try:
                if r.test(ctx):
                    path = self._resolve_file(r.file)
                    if path:
                        return path, r.title, r.file
                    if best is None:
                        best = r
                    if r.file not in self.missing_reported:
                        self.missing_reported.add(r.file)
                        self._log("нет файла %s — беру следующий по приоритету" % r.file)
            except Exception:
                continue
        return None, (best.title if best else "LAST MAN STANDING"), (best.file if best else "")

    # ---------------- воспроизведение ----------------
    def trigger(self, surv, sskin, kill, kskin, fade_ms=1200, loop=True, **extra):
        """Включить тему LMS. Повторный вызов с той же парой ничего не ломает."""
        ctx = (_sid(surv), _sid(sskin), _sid(kill), _sid(kskin))
        if self.active and ctx == self.last_ctx:
            return self.title
        self.last_ctx = ctx
        path, title, fname = self.resolve(surv, sskin, kill, kskin, **extra)
        self.title = title
        self.track = fname
        self.active = True
        self.banner_t = 4.5
        self._log("LMS → %s  (%s)" % (title, fname or "нет файла"))
        if self.ok and path:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.music.load(path)
                pygame.mixer.music.set_volume(self.volume)
                pygame.mixer.music.play(-1 if loop else 0, fade_ms=fade_ms)
            except Exception as e:
                self._log("ошибка воспроизведения: %s" % e)
        return title

    def stop(self, fade_ms=900):
        self.active = False
        self.last_ctx = None
        self.banner_t = 0.0
        if self.ok:
            try:
                pygame.mixer.music.fadeout(fade_ms)
            except Exception:
                pass

    def set_volume(self, v):
        self.volume = max(0.0, min(1.0, v))
        if self.ok:
            try:
                pygame.mixer.music.set_volume(self.volume)
            except Exception:
                pass

    def duck(self, v=0.35):
        """приглушить (например, во время пазла)"""
        if self.ok:
            try:
                pygame.mixer.music.set_volume(self.volume * v)
            except Exception:
                pass

    def unduck(self):
        self.set_volume(self.volume)

    def is_playing(self):
        if not self.ok:
            return self.active
        try:
            return bool(pygame.mixer.music.get_busy())
        except Exception:
            return False

    def update(self, dt):
        self.pulse += dt
        if self.banner_t > 0:
            self.banner_t -= dt

    # ---------------- экранная плашка ----------------
    def draw_banner(self, surf, font_big=None, font_small=None):
        """Показывает 'LAST MAN STANDING' + название темы первые ~4.5 секунды."""
        if not self.active or self.banner_t <= 0 or pygame is None:
            return
        W = surf.get_width()
        a = min(1.0, self.banner_t / 0.6) * min(1.0, (4.5 - self.banner_t) / 0.4 + 0.2)
        a = max(0.0, min(1.0, a))
        glow = 0.65 + 0.35 * math.sin(self.pulse * 6.0)
        fb = font_big or pygame.font.Font(None, 54)
        fs = font_small or pygame.font.Font(None, 22)

        t1 = fb.render("LAST MAN STANDING", True, (255, int(60 + 70 * glow), int(60 + 40 * glow)))
        t2 = fs.render(self.title, True, (240, 226, 190))
        w = max(t1.get_width(), t2.get_width()) + 60
        h = t1.get_height() + t2.get_height() + 28
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (10, 8, 12, int(190 * a)), (0, 0, w, h), border_radius=12)
        pygame.draw.rect(panel, (200, 50, 50, int(230 * a)), (0, 0, w, h), 2, border_radius=12)
        panel.blit(t1, (w // 2 - t1.get_width() // 2, 10))
        panel.blit(t2, (w // 2 - t2.get_width() // 2, 12 + t1.get_height()))
        panel.set_alpha(int(255 * a))
        surf.blit(panel, (W // 2 - w // 2, 150))


# ============================================================ ДЕТЕКТОР "ПОСЛЕДНЕГО ВЫЖИВШЕГО"
class LastManTracker:
    """
    Следит за составом живых выживших и сам дёргает LMSManager,
    когда остаётся ровно один (в т.ч. если это игрок).
    """
    def __init__(self, lms):
        self.lms = lms
        self.fired = False
        self.who = None          # 'player' | бот-объект | None

    def reset(self):
        self.fired = False
        self.who = None
        self.lms.stop(600)

    def check(self, player_alive, bots, get_ids, **extra):
        """
        player_alive : bool
        bots         : список ботов (dict с ключами alive/down)
        get_ids      : callable(who) -> (surv_id, surv_skin, kill_id, kill_skin)
        """
        standing = []
        if player_alive:
            standing.append('player')
        for b in bots:
            if b.get('alive') and not b.get('down'):
                standing.append(b)
        if len(standing) == 1 and not self.fired:
            self.fired = True
            self.who = standing[0]
            s, ss, k, ks = get_ids(self.who)
            self.lms.trigger(s, ss, k, ks, **extra)
            return True
        if len(standing) > 1 and self.fired:
            # кого-то подняли — тема выключается
            self.fired = False
            self.who = None
            self.lms.stop(800)
        return False


# ============================================================ САМОПРОВЕРКА
if __name__ == "__main__":
    m = LMSManager(verbose=True)
    print("\nПапка:", m.folder)
    print("Файлов найдено:", len(m.available))
    print("\n--- тест подбора ---")
    cases = [
        ("elliot", "elliot_friend", "johndoe", "johndoe_annihilation"),
        ("shed", "shed_heartbroken", "1x1", "1x1_hacklord"),
        ("guest", "guest_guard", "1x1", "1x1_pestilence"),
        ("guest", "guest_guard", "noli", "noli_possessed"),
        ("twotime", "twotime_ghoul", "1x1", "1x1_diva"),
        ("janedoe", "", "johndoe", "johndoe_def"),
        ("noob", "noob_def", "guest666", ""),
        ("shed", "shed_def", "1x1", "1x1_def"),
        ("noob", "noob_def", "johndoe", "johndoe_gasharpoon"),
        ("noob", "noob_def", "c00l", "c00l_cupcakes"),
        ("noob", "noob_def", "jason", "jason_vanity"),
        ("taph", "taph_def", "007n7", "007n7_def"),
        ("chance", "chance_gold", "jason", "jason_def"),
        ("noob", "noob_def", "jason", "jason_def"),
    ]
    for c in cases:
        p, t, f = m.resolve(*c)
        mark = "OK " if p else "нет файла"
        print("%-58s -> %-46s [%s] %s" % (str(c), t, f, mark))
