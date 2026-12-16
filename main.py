import os
import sys
import json
import math
import array
import random
import shutil

# 讓 Windows 的中文輸入法在遊戲視窗裡顯示選字框（一定要在 import pygame 之前設定）
os.environ.setdefault("SDL_IME_SHOW_UI", "1")
import pygame
import asyncio

# ---- 網頁版（pygbag）----
IS_WEB = sys.platform == "emscripten"
if IS_WEB:
    import platform  # pygbag 提供，可以呼叫瀏覽器的 JavaScript
if IS_WEB:
    pygame.mixer.pre_init(44100, -16, 2, 4096)   # 大一點的聲音緩衝，畫面忙時聲音才不會斷
WEB_KEYS = {"players": "playing_card_club_players", "settings": "playing_card_club_settings"}


def web_load(kind):
    raw = platform.window.localStorage.getItem(WEB_KEYS[kind])
    return json.loads(str(raw)) if raw else None


def web_save(kind, data):
    try:
        platform.window.localStorage.setItem(WEB_KEYS[kind], json.dumps(data, ensure_ascii=False))
    except Exception:
        pass

# ======================================================================
# 檔案路徑
#   期末報告/                ← BASE_DIR（放這支程式的資料夾）
#   ├─ 玩牌俱樂部.py
#   ├─ players.json          ← 玩家存檔（程式自動建立）
#   ├─ settings.json         ← 音樂設定（程式自動建立）
#   ├─ card/                 ← 卡牌圖片：spades_A.png … card_back.png、joker_black.png
#   ├─ UI/                   ← 背景、按鈕、面板等介面圖片
#   ├─ music/                ← 背景音樂：.mp3 / .ogg / .wav / .flac
#   └─ sounds/               ← 音效：win、lose、push、deal、pair、joker、click
# 如果程式放在別的地方，把 MANUAL_DIR 填成「期末報告」資料夾的完整路徑即可。
# ======================================================================
MANUAL_DIR = r""
CARD_MARKERS = ("card_back.png", "spades_A.png")


def find_sub(base, *names):
    """在 base 底下找資料夾（不分大小寫，例如 UI 和 ui 都可以），找不到回傳 None。"""
    try:
        entries = {e.lower(): e for e in os.listdir(base) if os.path.isdir(os.path.join(base, e))}
    except OSError:
        return None
    for name in names:
        if name.lower() in entries:
            return os.path.join(base, entries[name.lower()])
    return None


def has_cards(d):
    return bool(d) and any(os.path.exists(os.path.join(d, m)) for m in CARD_MARKERS)


def find_card_dir(base):
    # 1. 期末報告/card（或 cards）  2. 期末報告 本身（舊的放法）  3. card 底下再一層子資料夾
    for d in (find_sub(base, "card", "cards"), base, find_sub(base, "poker_cards_casino_vip_png")):
        if has_cards(d):
            return d
    card_root = find_sub(base, "card", "cards")
    if card_root:
        for root, dirs, _ in os.walk(card_root):
            if has_cards(root):
                return root
            if root.count(os.sep) - card_root.count(os.sep) >= 2:
                dirs[:] = []
    return None


def find_game_dir():
    candidates = []
    if MANUAL_DIR:
        candidates.append(MANUAL_DIR)
    try:
        candidates.append(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        pass
    if sys.argv and sys.argv[0]:
        candidates.append(os.path.dirname(os.path.abspath(sys.argv[0])))
    candidates.append(os.getcwd())

    for base in candidates:
        card_dir = find_card_dir(base)
        if card_dir:
            return base, card_dir, True
    # 舊版的位置：下載資料夾裡的卡牌包
    old = os.path.join(os.path.expanduser("~"), "Downloads", "poker_55cards_casino_vip_png")
    if has_cards(old):
        return candidates[0], old, True
    base = candidates[0]
    return base, os.path.join(base, "card"), False


BASE_DIR, CARD_DIR, CARDS_FOUND = find_game_dir()
UI_DIR = find_sub(BASE_DIR, "UI") or os.path.join(BASE_DIR, "UI")
UI_DIRS = [d for d in (UI_DIR, find_sub(BASE_DIR, "UI2")) if d]
MUSIC_DIR = find_sub(BASE_DIR, "music") or os.path.join(BASE_DIR, "music")
SOUND_DIR = find_sub(BASE_DIR, "sounds", "sound") or os.path.join(BASE_DIR, "sounds")
PLAYER_FILE = os.path.join(BASE_DIR, "players.json")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
MUSIC_EXT = (".mp3", ".ogg", ".wav", ".flac")
MUSIC_MODES = ["依序循環", "隨機播放", "單曲循環"]

WIDTH, HEIGHT = 1280, 720
CARD_W, CARD_H = 80, 116
FPS = 30
ANIM_MS = 380          # 一張牌飛行的時間（毫秒）
DEAL_GAP = 140         # 連續發牌時，每張牌間隔的時間
DECK_POS = (WIDTH - 80, 168, 0)   # 21 點牌堆位置 (中心 x, 中心 y, 旋轉角度)，在莊家那一排的右邊
PILE_POS = (WIDTH // 2, 352, 0)   # 抽鬼牌丟牌的位置（桌子正中間）
BJ_HAND_Y = 420                   # 21 點玩家手牌的上緣 y（對齊背景下方的虛線框）

TABLE_GREEN = (22, 101, 62)
TABLE_DARK = (14, 70, 43)
GOLD = (212, 175, 55)
WHITE = (255, 255, 255)
BLACK = (20, 20, 20)
CREAM = (250, 245, 230)
RED = (200, 45, 45)
YELLOW = (255, 220, 90)
GRAY = (120, 120, 120)
CARD_BACK = (125, 22, 35)
BTN_BLUE = (40, 70, 140)
BTN_GREEN = (30, 130, 70)
BTN_RED = (170, 40, 40)
BTN_GOLD = (170, 130, 30)
BTN_GRAY = (90, 90, 90)

JOKER = 0
SUITS = ["黑桃", "紅心", "方塊", "梅花"]
SUIT_FILES = ["spades", "hearts", "diamonds", "clubs"]
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]


def format_card(n):
    if n == JOKER:
        return "鬼牌"
    return f"{SUITS[(n - 1) // 13]}{RANKS[(n - 1) % 13]}"


def card_filename(n):
    if n == JOKER:
        return "joker_black.png"
    return f"{SUIT_FILES[(n - 1) // 13]}_{RANKS[(n - 1) % 13]}.png"


def get_value(n):
    rank_index = (n - 1) % 13
    if rank_index == 0:
        return 11
    elif rank_index >= 9:
        return 10
    else:
        return rank_index + 1


def calculate_score(hand_numbers):
    scores = [get_value(n) for n in hand_numbers]
    total = sum(scores)
    ace_count = scores.count(11)
    while total > 21 and ace_count > 0:
        total -= 10
        ace_count -= 1
    return total


def get_rank(n):
    return (n - 1) % 13


def sort_key(n):
    return (99, 0) if n == JOKER else (get_rank(n), n)


def discard_pairs(hand):
    waiting, kept, discarded = {}, [], []
    for c in hand:
        if c == JOKER:
            kept.append(c)
            continue
        r = get_rank(c)
        if r in waiting:
            discarded.append(waiting.pop(r))
            discarded.append(c)
        else:
            waiting[r] = c
    kept.extend(waiting.values())
    hand[:] = kept
    return discarded


def behind_rate(behind):
    return {1: 0.2, 2: 0.4, 3: 0.6, 4: 0.8, 5: 1.0}.get(behind, 0.5)


def spread(n, start, length, size):
    """把 n 張牌平均排在 start 開始、長度 length 的範圍內，回傳每張牌的起點；放不下就自動重疊。"""
    if n == 0:
        return []
    step = size + 10 if n == 1 else min(size + 10, (length - size) / (n - 1))
    total = size + step * (n - 1)
    first = start + (length - total) / 2
    return [first + i * step for i in range(n)]


START_POINTS = 500
MAX_PLAYERS = 10
REFILL_POINTS = 100
MAX_TABLE = 4                 # 一桌最多 4 人（21 點的真人玩家、抽鬼牌的總人數）
OM_REWARDS = [30, 20, 10]     # 抽鬼牌第 1、2、3 名加的點數
OM_PENALTY = 20               # 拿到鬼牌扣的點數
STAT_KEYS = ["bj_games", "bj_wins", "bj_losses", "bj_pushes", "om_games", "om_first", "om_joker"]

LOAD_ERROR = ""


def new_stats():
    return {k: 0 for k in STAT_KEYS}


def safe_int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def normalize_players(data):
    if isinstance(data, list):
        data = {str(d.get("name", f"玩家{i + 1}")): d for i, d in enumerate(data) if isinstance(d, dict)}
    if not isinstance(data, dict):
        raise ValueError("檔案內容不是玩家名單")
    players = {}
    for name, v in data.items():
        stats_src = {}
        if isinstance(v, dict):
            points = v.get("points", v.get("point", v.get("score", START_POINTS)))
            refills = v.get("refills", v.get("refill", 0))
            if isinstance(v.get("stats"), dict):
                stats_src = v["stats"]
        else:
            points, refills = v, 0
        stats = {k: safe_int(stats_src.get(k, 0)) for k in STAT_KEYS}
        players[str(name)] = {"points": int(points), "refills": int(refills), "stats": stats}
    return dict(list(players.items())[:MAX_PLAYERS])


def load_players():
    global LOAD_ERROR
    LOAD_ERROR = ""
    if IS_WEB:
        try:
            data = web_load("players")
            return normalize_players(data) if data else {}
        except Exception as e:
            LOAD_ERROR = f"讀取瀏覽器記錄失敗（{type(e).__name__}），先用空白名單開始"
            return {}
    if not os.path.exists(PLAYER_FILE):
        return {}
    data, last_error = None, None
    for enc in ("utf-8-sig", "cp950"):
        try:
            with open(PLAYER_FILE, "r", encoding=enc) as f:
                data = json.load(f)
            break
        except (UnicodeDecodeError, json.JSONDecodeError, OSError) as e:
            last_error = e
    try:
        if data is None:
            raise last_error
        return normalize_players(data)
    except Exception as e:
        backup = os.path.join(BASE_DIR, "players_backup.json")
        try:
            import shutil
            shutil.copy(PLAYER_FILE, backup)
        except OSError:
            pass
        LOAD_ERROR = f"讀取 players.json 失敗（{type(e).__name__}: {e}），原檔已備份成 players_backup.json"
        return {}


def save_players(players):
    if IS_WEB:
        web_save("players", players)
        return
    with open(PLAYER_FILE, "w", encoding="utf-8") as f:
        json.dump(players, f, ensure_ascii=False, indent=2)


DEFAULT_SETTINGS = {"playlist": [], "mode": MUSIC_MODES[0], "volume": 0.5, "autoplay": True, "sfx": True}


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    try:
        if IS_WEB:
            data = web_load("settings")
        else:
            with open(SETTINGS_FILE, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
        if isinstance(data, dict):
            settings.update({k: data[k] for k in DEFAULT_SETTINGS if k in data})
    except Exception:
        pass
    if settings["mode"] not in MUSIC_MODES:
        settings["mode"] = MUSIC_MODES[0]
    if not isinstance(settings["playlist"], list):
        settings["playlist"] = []
    try:
        settings["volume"] = max(0.0, min(1.0, float(settings["volume"])))
    except (TypeError, ValueError):
        settings["volume"] = 0.5
    return settings


def save_settings(settings):
    if IS_WEB:
        web_save("settings", settings)
        return
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


# 沒有放音效檔時，用程式合成的簡單聲音代替（每個音是 (頻率, 毫秒)，頻率 0 代表停頓）
FALLBACK_SOUNDS = {
    "click": [(880, 35)],
    "deal": [(1300, 22), (800, 22)],
    "pair": [(660, 80), (880, 120)],
    "joker": [(220, 180), (175, 260)],
    "win": [(523, 110), (659, 110), (784, 110), (0, 40), (1047, 320)],
    "lose": [(392, 240), (330, 240), (262, 520)],
    "push": [(523, 140), (0, 60), (523, 140)],
}


def nine_slice(img, w, h, border):
    """把介面圖片縮放成 w×h：四個角維持原樣，邊和中間拉伸，圓角和外框才不會變形。"""
    iw, ih = img.get_size()
    b = max(1, min(border, iw // 2 - 1, ih // 2 - 1, w // 2, h // 2))
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    xs_src, xs_dst = [0, b, iw - b, iw], [0, b, w - b, w]
    ys_src, ys_dst = [0, b, ih - b, ih], [0, b, h - b, h]
    for i in range(3):
        for j in range(3):
            sw, sh = xs_src[i + 1] - xs_src[i], ys_src[j + 1] - ys_src[j]
            dw, dh = xs_dst[i + 1] - xs_dst[i], ys_dst[j + 1] - ys_dst[j]
            if sw <= 0 or sh <= 0 or dw <= 0 or dh <= 0:
                continue
            piece = img.subsurface(pygame.Rect(xs_src[i], ys_src[j], sw, sh))
            if (sw, sh) != (dw, dh):
                piece = pygame.transform.smoothscale(piece, (dw, dh))
            out.blit(piece, (xs_dst[i], ys_dst[j]))
    return out


def synth_sound(notes, volume=0.35):
    init = pygame.mixer.get_init()
    if not init or init[1] != -16:
        return None
    freq, _, channels = init
    samples = array.array("h")
    for f, ms in notes:
        n = int(freq * ms / 1000)
        attack = max(1, int(freq * 0.008))
        for i in range(n):
            if f:
                env = min(1.0, i / attack) * (1 - i / n)
                v = int(32767 * volume * env * math.sin(2 * math.pi * f * i / freq))
            else:
                v = 0
            for _ in range(channels):
                samples.append(v)
    return pygame.mixer.Sound(buffer=samples.tobytes())


RULES = {
    "bj": [
        ("【21 點】", YELLOW),
        ("目標：手牌點數越接近 21 越好，但超過 21 就是爆牌。", WHITE),
        ("A 算 11 或 1（自動選對你有利的），J、Q、K 算 10，其他照牌面。", WHITE),
        (f"最多 {MAX_TABLE} 位玩家一起對戰電腦莊家。開局每人各拿 2 張牌，莊家也拿 2 張。", WHITE),
        ("依序輪流：按「補牌」再拿一張，按「停牌」換下一位。", WHITE),
        ("大家都停牌後，莊家點數小於 17 會一直補牌，再分別和每位玩家比點數。", WHITE),
        ("", WHITE),
        ("【玩家與下注】", YELLOW),
        (f"開始前選 1～{MAX_TABLE} 位玩家（可建立新玩家，名字可用中文），起始 500 點，最多記錄 10 名。", WHITE),
        ("每人各自下注 0（不下注）到全部點數。贏了得到下注的 100%，平手退回。", WHITE),
        ("爆牌：輸掉全部下注。", WHITE),
        ("停牌後點數比莊家低：依落後點數扣分", WHITE),
        ("   落後 1 點扣 20%、2 點扣 40%、3 點扣 60%、4 點扣 80%、5 點扣 100%、6 點以上扣 50%", WHITE),
        ("點數用完時可以加 100 點。每局輸贏都會記入「戰績統計」。", WHITE),
    ],
    "om": [
        ("【抽鬼牌】", YELLOW),
        (f"使用 52 張牌加 1 張鬼牌，全部平均發給所有玩家（最多 {MAX_TABLE} 人圍成一桌）。", WHITE),
        ("點數相同的兩張牌（不分花色）可以配成一對丟掉，發完牌會先自動丟掉。", WHITE),
        ("輪到你時，可以從「任何一位」還有牌的對手手中抽一張牌（看不到牌面）。", WHITE),
        ("抽到能配對就丟掉。手牌先出完的人安全過關，最後留著鬼牌的人輸。", WHITE),
        ("", WHITE),
        ("【玩家與計分】", YELLOW),
        (f"從玩家名單選 1～{MAX_TABLE} 位真人玩家，空位可以補電腦（總人數 2～{MAX_TABLE} 人）。", WHITE),
        (f"過關名次加分：第 1 名 +{OM_REWARDS[0]}、第 2 名 +{OM_REWARDS[1]}、第 3 名 +{OM_REWARDS[2]}；"
         f"拿到鬼牌的人 -{OM_PENALTY}（最低扣到 0）。", WHITE),
        ("電腦不計分。結果會寫入存檔與「戰績統計」。", WHITE),
        ("多位真人玩家時，換人會先遮住畫面，", WHITE),
        ("輪到的人按「顯示手牌」才會看到自己的牌，抽完按「隱藏手牌」換下一位。", WHITE),
    ],
}


class Button:
    def __init__(self, rect, text, action, color, always=False):
        self.rect = rect
        self.text = text
        self.action = action
        self.color = color
        self.always = always      # True：牌在飛的時候也可以按（例如對局中的音樂控制）


def find_font_path():
    bundled = os.path.join(BASE_DIR, "fonts", "jf-openhuninn-2.1.ttf")
    if os.path.exists(bundled):
        return bundled
    for name in ["microsoftjhenghei", "microsoftjhengheiui", "microsoftyahei", "mingliu",
                 "pmingliu", "simhei", "notosanscjktc", "notosanscjk", "pingfangtc", "heiti tc"]:
        path = pygame.font.match_font(name)
        if path:
            return path
    return None


class App:
    def __init__(self):
        pygame.init()
        if IS_WEB:
            try:
                pygame.mixer.quit()
                pygame.mixer.init(44100, -16, 2, 4096)
            except pygame.error:
                pass
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("玩牌俱樂部 - 21 點 / 抽鬼牌")
        self.clock = pygame.time.Clock()
        self.font_path = find_font_path()
        self.fonts = {}
        self.images = {}
        self.buttons = []
        self.overlay = None
        self.message = ""
        self.input_text = ""
        self.ime_text = ""          # 中文輸入法正在組字、還沒按下確定的文字
        self.state = "menu"
        self.rule_tab = "bj"
        pygame.key.start_text_input()

        self.players = load_players()
        self.bj_name = None
        self.bet = 0
        self.delete_target = None

        self.pick_mode = "bj"       # 玩家選單是替哪個遊戲選人："bj" 或 "om"
        self.picked = []            # 已選的玩家名字（照點選順序）
        self.bj_names = []
        self.bets = {}
        self.bet_idx = 0
        self.bj_hands = []
        self.dealer_hand = []
        self.bj_turn = 0
        self.bj_over = False
        self.bj_result = ""

        self.om_names = []
        self.om_ai_count = 1

        self.anims = []             # 正在飛的牌
        self.timers = []            # 等一下要做的事 (時間, 函式)
        self.card_cache = {}
        self.ui_cache = {}
        self.ui_files = sorted({f for d in UI_DIRS if os.path.isdir(d) for f in os.listdir(d) if f.lower().endswith(".png")})
        self.stats_return = "menu"

        self.settings = load_settings()
        self.init_audio()

    # ---------------- 音效與背景音樂 ----------------
    def init_audio(self):
        self.sounds = {}
        self.playlist = []
        self.music_file = None
        self.music_playing = False
        self.music_page = 0
        self.music_msg = ""
        self.music_msg_error = False
        self.music_msg_until = 0
        self.music_delete_target = None
        self.music_mini_open = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self.audio_ok = bool(pygame.mixer.get_init())
        except pygame.error:
            self.audio_ok = False
        for d in (MUSIC_DIR, SOUND_DIR):
            try:
                os.makedirs(d, exist_ok=True)
            except OSError:
                pass
        if not self.audio_ok:
            return
        for name, notes in FALLBACK_SOUNDS.items():
            snd = None
            for ext in (".wav", ".ogg", ".mp3"):
                path = os.path.join(SOUND_DIR, name + ext)
                if os.path.exists(path):
                    try:
                        snd = pygame.mixer.Sound(path)
                        break
                    except pygame.error:
                        snd = None
            if snd is None:
                snd = synth_sound(notes)
            if snd is not None:
                self.sounds[name] = snd
        pygame.mixer.music.set_volume(self.settings["volume"])
        self.scan_music()
        if self.settings["autoplay"] and self.playlist:
            self.music_play(0)

    def play_sound(self, name):
        if self.audio_ok and self.settings["sfx"] and name in self.sounds:
            self.sounds[name].play()

    def scan_music(self):
        files = []
        if os.path.isdir(MUSIC_DIR):
            files = sorted(f for f in os.listdir(MUSIC_DIR) if f.lower().endswith(MUSIC_EXT))
        saved = [f for f in self.settings["playlist"] if f in files]
        self.playlist = saved + [f for f in files if f not in saved]
        self.settings["playlist"] = list(self.playlist)
        save_settings(self.settings)
        if self.music_file not in self.playlist:
            self.music_stop()

    def music_play(self, idx):
        if not self.audio_ok or not self.playlist:
            return
        idx %= len(self.playlist)
        name = self.playlist[idx]
        try:
            pygame.mixer.music.load(os.path.join(MUSIC_DIR, name))
            pygame.mixer.music.play()
            self.music_started = pygame.time.get_ticks()
            self.music_file = name
            self.music_playing = True
            if getattr(self, "music_msg_error", False):
                self.music_msg = ""
        except pygame.error as e:
            self.music_playing = False
            self.music_notice(f"無法播放「{name}」：{e}", error=True)

    def music_stop(self):
        self.music_playing = False
        if self.audio_ok:
            pygame.mixer.music.stop()
            if hasattr(pygame.mixer.music, "unload"):     # pygame 2 才有：放開檔案，Windows 才能刪除
                pygame.mixer.music.unload()

    # ---------------- 匯入、刪除音樂 ----------------
    def ask_music_files(self):
        """跳出 Windows 的「開啟檔案」視窗讓使用者選音樂檔，回傳選到的路徑清單。"""
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)       # 讓選檔視窗出現在遊戲視窗前面
        try:
            paths = filedialog.askopenfilenames(
                parent=root, title="選擇要匯入的音樂（可以一次選很多首）",
                filetypes=[("音樂檔", "*.mp3 *.ogg *.wav *.flac"), ("所有檔案", "*.*")])
        finally:
            root.destroy()
        return list(paths)

    def music_import(self):
        if IS_WEB:
            self.music_notice("網頁版不能匯入音樂，想加歌請用電腦版", error=True)
            return
        try:
            paths = self.ask_music_files()
        except Exception as e:                   # 沒有 tkinter 或開不了選檔視窗
            self.music_notice(f"無法開啟選檔視窗（{e}），請直接把檔案複製到 music 資料夾", error=True)
            return
        os.makedirs(MUSIC_DIR, exist_ok=True)
        added, skipped = [], []
        for src in paths:
            name = os.path.basename(src)
            if not name.lower().endswith(MUSIC_EXT):
                skipped.append(name)
                continue
            base, ext = os.path.splitext(name)
            dst, k = os.path.join(MUSIC_DIR, name), 2
            while os.path.exists(dst):           # 同名就改成「歌名 (2).mp3」
                if os.path.samefile(src, dst):
                    break
                dst = os.path.join(MUSIC_DIR, f"{base} ({k}){ext}")
                k += 1
            try:
                if not os.path.exists(dst):
                    shutil.copy2(src, dst)
                added.append(os.path.basename(dst))
            except OSError as e:
                self.music_notice(f"匯入「{name}」失敗：{e}", error=True)
                return
        self.scan_music()
        if added:
            self.music_page = max(0, (len(self.playlist) - 1) // 9)     # 跳到最後一頁看新加的歌
            msg = f"已匯入 {len(added)} 首"
            if skipped:
                msg += f"，略過 {len(skipped)} 個不是 mp3／ogg／wav／flac 的檔案"
            self.music_notice(msg)
        elif skipped:
            self.music_notice("選到的檔案不是 mp3、ogg、wav 或 flac，沒有匯入", error=True)

    def ask_music_delete(self, name):
        self.music_delete_target = name
        self.overlay = "music_delete"

    def music_delete(self):
        name = self.music_delete_target
        self.overlay = None
        if IS_WEB:
            self.music_notice("網頁版不能刪除歌曲，想刪歌請用電腦版", error=True)
            return
        if name == self.music_file:
            self.music_stop()
        try:
            os.remove(os.path.join(MUSIC_DIR, name))
        except OSError as e:
            self.music_notice(f"刪除「{name}」失敗：{e}", error=True)
            return
        self.scan_music()
        self.music_notice(f"已刪除「{name}」")

    def music_notice(self, msg, error=False):
        self.music_msg = msg
        self.music_msg_error = error
        self.music_msg_until = pygame.time.get_ticks() + 5000

    def draw_music_delete(self):
        self.buttons = []
        self.panel(0, 0, WIDTH, HEIGHT, 120)
        x, y, w, h = WIDTH // 2 - 250, 240, 500, 220
        self.popup_frame("popup_confirm", x, y, w, h)
        self.text("刪除音樂", WIDTH // 2, y + 12, 26, GOLD, "center")
        name = self.fit_text(self.music_delete_target, 24, w - 60)
        self.text(f"確定要刪除「{name}」嗎？", WIDTH // 2, y + 64, 24, WHITE, "center")
        self.text("檔案會從 music 資料夾刪除", WIDTH // 2, y + 104, 18, YELLOW, "center")
        self.button(x + 60, y + 145, 160, 55, "確定刪除", self.music_delete, BTN_RED)
        self.button(x + 280, y + 145, 160, 55, "取消", lambda: setattr(self, "overlay", None), BTN_GRAY)

    def music_toggle(self):
        if self.music_playing:
            self.music_stop()
        else:
            cur = self.playlist.index(self.music_file) if self.music_file in self.playlist else 0
            self.music_play(cur)

    def music_step(self, d, auto=False):
        if not self.playlist:
            return
        cur = self.playlist.index(self.music_file) if self.music_file in self.playlist else -1
        mode = self.settings["mode"]
        if auto and mode == "單曲循環" and cur >= 0:
            nxt = cur
        elif mode == "隨機播放" and len(self.playlist) > 1:
            nxt = random.choice([i for i in range(len(self.playlist)) if i != cur])
        else:
            nxt = cur + d
        # 遇到壞掉、無法播放的檔案就跳過，最多試完整個清單一輪
        for _ in range(len(self.playlist)):
            self.music_play(nxt)
            if self.music_playing:
                break
            nxt = (nxt % len(self.playlist)) + (1 if d >= 0 else -1)

    def music_move(self, idx, d):
        j = idx + d
        if 0 <= j < len(self.playlist):
            self.playlist[idx], self.playlist[j] = self.playlist[j], self.playlist[idx]
            self.settings["playlist"] = list(self.playlist)
            save_settings(self.settings)

    def set_setting(self, key, value):
        self.settings[key] = value
        if key == "volume" and self.audio_ok:
            pygame.mixer.music.set_volume(value)
        save_settings(self.settings)

    def update_music(self):
        # 一首播完 get_busy() 會變成 False，這時依照播放順序換下一首
        if pygame.time.get_ticks() - getattr(self, "music_started", 0) < 3000:
            return
        if self.audio_ok and self.music_playing and not pygame.mixer.music.get_busy():
            self.music_step(1, auto=True)

    # ---------------- 動畫與計時 ----------------
    def later(self, ms, func):
        self.timers.append((pygame.time.get_ticks() + ms, func))

    def run_timers(self):
        now = pygame.time.get_ticks()
        due = [t for t in self.timers if t[0] <= now]
        self.timers = [t for t in self.timers if t[0] > now]
        for _, func in due:
            func()

    def add_anim(self, card, src, dst, delay=0, face=False, hide=True, wait=False, sound="deal"):
        """讓一張牌從 src 飛到 dst。src、dst 都是 (中心 x, 中心 y, 角度)。
        hide=True：飛行中，目的地手牌裡先不畫這張牌；wait=True：還沒開始飛之前先停在原處。"""
        self.anims.append({"card": card, "src": src, "dst": dst, "t0": pygame.time.get_ticks() + delay,
                           "dur": ANIM_MS, "face": face, "hide": hide, "wait": wait})
        if sound:
            self.later(delay, lambda: self.play_sound(sound))

    def anim_left(self):
        now = pygame.time.get_ticks()
        return max([a["t0"] + a["dur"] - now for a in self.anims] + [0])

    def flying(self):
        return {a["card"] for a in self.anims if a["hide"]}

    def card_surface(self, n, face_up=True, highlight=False):
        key = (n if face_up else None, face_up, highlight)
        if key not in self.card_cache:
            surf = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
            old, self.screen = self.screen, surf
            try:
                self.draw_card(n, 0, 0, face_up, highlight)
            finally:
                self.screen = old
            self.card_cache[key] = surf
        return self.card_cache[key]

    def blit_card(self, n, cx, cy, angle=0, face_up=True, highlight=False):
        surf = self.card_surface(n, face_up, highlight)
        if angle:
            surf = pygame.transform.rotate(surf, angle)
        self.screen.blit(surf, surf.get_rect(center=(int(cx), int(cy))))

    @staticmethod
    def slot_rect(slot):
        cx, cy, angle = slot
        w, h = (CARD_H, CARD_W) if angle % 180 else (CARD_W, CARD_H)
        return pygame.Rect(int(cx - w / 2), int(cy - h / 2), w, h)

    def draw_anims(self):
        now = pygame.time.get_ticks()
        alive = []
        for a in self.anims:
            t = (now - a["t0"]) / a["dur"]
            if t >= 1:
                continue
            alive.append(a)
            if t < 0:
                if a["wait"]:
                    self.blit_card(a["card"], *a["src"], face_up=a["face"])
                continue
            e = 1 - (1 - t) ** 3
            (x0, y0, r0), (x1, y1, r1) = a["src"], a["dst"]
            self.blit_card(a["card"], x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, r0 + (r1 - r0) * e, a["face"])
        self.anims = alive

    # ---------------- 介面圖片（UI 資料夾） ----------------
    COLOR_NAMES = {BTN_GREEN: "green", BTN_BLUE: "blue", BTN_RED: "red", BTN_GOLD: "gold", BTN_GRAY: "gray"}

    def ui(self, name):
        """讀取 UI 資料夾裡的圖片（原尺寸、不縮放），找不到就回傳 None，改用原本的色塊畫法。"""
        if name not in self.ui_cache:
            img = None
            path = next((p for p in (os.path.join(d, name + ".png") for d in UI_DIRS) if os.path.exists(p)), "")
            if path:
                try:
                    img = pygame.image.load(path).convert_alpha()
                except pygame.error:
                    img = None
            self.ui_cache[name] = img
        return self.ui_cache[name]

    def ui_sized(self, key, w, h, names, fallback_names=(), border=16):
        """先找剛好 w×h 的圖；沒有的話拿 fallback 圖用九宮格縮放成 w×h。"""
        ck = (key, w, h)
        if ck not in self.ui_cache:
            img = None
            for n in names:
                cand = self.ui(n)
                if cand is not None and cand.get_size() == (w, h):
                    img = cand
                    break
            if img is None:
                for n in list(fallback_names) + list(names):
                    cand = self.ui(n)
                    if cand is not None:
                        img = cand if cand.get_size() == (w, h) else nine_slice(cand, w, h, border)
                        break
            self.ui_cache[ck] = img
        return self.ui_cache[ck]

    def button_image(self, w, h, color, hover):
        bkey = ("btn_cache", w, h, color, hover)
        if bkey not in self.ui_cache:
            self.ui_cache[bkey] = self._button_image(w, h, color, hover)
        return self.ui_cache[bkey]

    def _button_image(self, w, h, color, hover):
        cname = self.COLOR_NAMES.get(color)
        if cname is None:
            return None
        names = [f"btn_{w}x{h}_{cname}"]
        if cname == "green":
            names.append(f"btn_{w}x{h}_on")       # 切換型按鈕：選中
        elif cname == "gray":
            names.append(f"btn_{w}x{h}_off")      # 切換型按鈕：未選中
        if hover:
            names = [n + "_hover" for n in names] + [f"btn_{w}x{h}_hover"]
        # 沒有這個尺寸時，找同顏色、高度最接近的按鈕來縮放
        suffix = "_hover" if hover else ""
        same_color = []
        for f in self.ui_files:
            parts = f[:-4].split("_")
            if len(parts) >= 3 and parts[0] == "btn" and parts[2] == cname and \
                    f[:-4].endswith(cname + suffix) and "x" in parts[1]:
                bw, bh = (int(v) for v in parts[1].split("x"))
                same_color.append((abs(bh - h), abs(bw - w), f[:-4]))
        fallback = [n for _, _, n in sorted(same_color)]
        return self.ui_sized(("btn", cname, hover), w, h, names, fallback, border=min(16, h // 3))

    def font(self, size):
        if size not in self.fonts:
            self.fonts[size] = pygame.font.Font(self.font_path, size)
        return self.fonts[size]

    def text(self, s, x, y, size=24, color=WHITE, align="left"):
        key = (s, size, tuple(color))
        cache = self.__dict__.setdefault("text_cache", {})
        surf = cache.get(key)
        if surf is None:
            if len(cache) > 600:
                cache.clear()
            surf = cache[key] = self.font(size).render(s, True, color)
        if align == "center":
            x -= surf.get_width() // 2
        elif align == "right":
            x -= surf.get_width()
        self.screen.blit(surf, (x, y))

    def button(self, x, y, w, h, text, action, color=BTN_BLUE, size=24, always=False):
        rect = pygame.Rect(x, y, w, h)
        hover = rect.collidepoint(pygame.mouse.get_pos()) and (always or not self.anims)
        img = self.button_image(w, h, color, hover)
        th = self.font(size).get_height()
        if img is not None:
            self.screen.blit(img, (x, y))
            # 文字加一點陰影，在亮色按鈕上也看得清楚
            self.text(text, x + w // 2 + 1, y + (h - th) // 2 + 2, size, (20, 25, 40), "center")
        else:
            c = tuple(min(255, v + 35) for v in color) if hover else color
            pygame.draw.rect(self.screen, c, rect, border_radius=10)
            pygame.draw.rect(self.screen, GOLD, rect, 2, border_radius=10)
        self.text(text, x + w // 2, y + (h - th) // 2, size, WHITE, "center")
        self.buttons.append(Button(rect, text, action, color, always))

    def hotspot(self, rect, action, name=""):
        self.buttons.append(Button(rect, name, action, None))

    PANEL_NAMES = ["panel_rules", "panel_bet", "panel_intro", "panel_cover", "panel_over", "panel_result", "panel_msg"]

    def panel(self, x, y, w, h, alpha=170, name=None):
        img = None
        if not (w >= WIDTH and h >= HEIGHT):      # 全畫面調暗（彈窗背後）不用圖片
            names = [name] if name else self.PANEL_NAMES
            fallback = ["panel_msg"] if h < 160 else ["panel_rules"]
            img = self.ui_sized(("panel", name), w, h, names, fallback, border=24)
        if img is not None:
            self.screen.blit(img, (x, y))
            return
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        s.fill((0, 0, 0, alpha))
        self.screen.blit(s, (x, y))

    def title(self, s):
        size = 34
        tw = self.font(size).size(s)[0]
        bar_y, bar_h = 10, 60
        bar = self.ui_sized("title_bar", max(600, tw + 160), bar_h, ["title_bar"], border=24)
        if bar is not None:
            self.screen.blit(bar, (WIDTH // 2 - bar.get_width() // 2, bar_y))
            # 依字型實際高度把文字放在底板正中間（中文字型的字通常偏下，再往上提 2 像素）
            ty = bar_y + (bar_h - self.font(size).get_height()) // 2 - 2
            self.text(s, WIDTH // 2, ty, size, GOLD, "center")
        else:
            self.text(s, WIDTH // 2, 25, 40, GOLD, "center")

    def fit_text(self, s, size, max_w):
        """文字太長時保留後半段、前面加「…」（路徑最重要的是後面的資料夾名稱）。"""
        if self.font(size).size(s)[0] <= max_w:
            return s
        while len(s) > 1 and self.font(size).size("…" + s)[0] > max_w:
            s = s[1:]
        return "…" + s

    def footer(self, s, color=(190, 220, 200), max_w=1180):
        self.text(self.fit_text(s, 15, max_w), 40, 664, 15, color)

    def go(self, state):
        self.state = state
        self.message = ""
        self.overlay = None

    def image(self, filename):
        if filename not in self.images:
            img = None
            path = os.path.join(CARD_DIR, filename)
            if os.path.exists(path):
                try:
                    img = pygame.transform.smoothscale(pygame.image.load(path).convert_alpha(), (CARD_W, CARD_H))
                except pygame.error:
                    img = None
            self.images[filename] = img
        return self.images[filename]

    def draw_card(self, n, x, y, face_up=True, highlight=False):
        rect = pygame.Rect(x, y, CARD_W, CARD_H)
        if face_up:
            img = self.image(card_filename(n))
            if img:
                self.screen.blit(img, (x, y))
            else:
                pygame.draw.rect(self.screen, CREAM, rect, border_radius=6)
                color = RED if n != JOKER and (n - 1) // 13 in (1, 2) else BLACK
                if n == JOKER:
                    self.text("鬼牌", x + CARD_W // 2, y + 45, 22, BLACK, "center")
                else:
                    self.text(SUITS[(n - 1) // 13], x + 6, y + 4, 18, color)
                    self.text(RANKS[(n - 1) % 13], x + CARD_W // 2, y + 45, 30, color, "center")
        else:
            img = self.image("card_back.png")
            if img:
                self.screen.blit(img, (x, y))
            else:
                pygame.draw.rect(self.screen, CARD_BACK, rect, border_radius=6)
                pygame.draw.rect(self.screen, GOLD, pygame.Rect(x + 6, y + 6, CARD_W - 12, CARD_H - 12), 2, border_radius=4)
        frame = self.ui("card_highlight") if highlight else None
        if frame is not None:
            self.screen.blit(frame, (x, y))
        else:
            pygame.draw.rect(self.screen, YELLOW if highlight else GOLD, rect, 3 if highlight else 1, border_radius=6)

    def card_rects(self, n, y):
        if n == 0:
            return []
        avail = WIDTH - 120
        step = CARD_W + 10 if n == 1 else min(CARD_W + 10, (avail - CARD_W) / (n - 1))
        total = CARD_W + step * (n - 1)
        start = (WIDTH - total) / 2
        return [pygame.Rect(int(start + i * step), y, CARD_W, CARD_H) for i in range(n)]

    def draw_hand(self, cards, y, face_up=True, highlight=None):
        hidden = self.flying()
        for c, r in zip(cards, self.card_rects(len(cards), y)):
            if c not in hidden:
                self.draw_card(c, r.x, r.y, face_up, c == highlight)

    def draw_menu(self):
        logo = self.ui("logo")
        if logo is not None:
            self.screen.blit(logo, (WIDTH // 2 - logo.get_width() // 2, 82))
        else:
            self.text("玩牌俱樂部", WIDTH // 2, 110, 72, GOLD, "center")
            self.text("21 點  ‧  抽鬼牌", WIDTH // 2, 200, 32, WHITE, "center")
        # 中間：主要的 4 顆按鈕（放在背景中間的框框裡）
        bx = WIDTH // 2 - 150
        self.button(bx, 290, 300, 60, "1. 21 點", lambda: self.open_picker("bj"), BTN_GREEN, 28)
        self.button(bx, 370, 300, 60, "2. 抽鬼牌", lambda: self.open_picker("om"), BTN_GREEN, 28)
        self.button(bx, 450, 300, 60, "遊戲說明", lambda: self.go("rules"), BTN_GOLD, 28)
        if not IS_WEB:
            self.button(bx, 530, 300, 60, "離開", self.quit, BTN_RED, 28)

        # 左下、右下：戰績統計、背景音樂（避開背景左右兩邊的撲克牌插圖）
        side_w, side_h, side_y = 240, 60, 618
        left_x, right_x = 70, WIDTH - 70 - side_w
        self.button(left_x, side_y, side_w, side_h, "戰績統計", lambda: self.open_stats("menu"), BTN_BLUE, 26)
        self.button(right_x, side_y, side_w, side_h, "背景音樂", lambda: self.go("music"), BTN_BLUE, 26)
        if self.music_playing:
            song = os.path.splitext(self.music_file)[0]
            short = song
            while self.font(16).size(f"♪ {short}…")[0] > side_w + 40 and len(short) > 1:
                short = short[:-1]
            if short != song:
                short += "…"
            self.text(f"正在播放：{short}", right_x + side_w // 2, side_y + side_h + 8, 16, YELLOW, "center")
        if not CARDS_FOUND:
            self.text("找不到卡牌圖片！目前用顏色代替。請確認卡牌圖片放在這個資料夾：", WIDTH // 2, 615, 16, (255, 150, 150), "center")
            self.text(CARD_DIR, WIDTH // 2, 638, 15, (255, 150, 150), "center")
            self.text("或在程式最上方的 MANUAL_DIR 填入「期末報告」資料夾的路徑", WIDTH // 2, 660, 15, (255, 150, 150), "center")
        elif not self.ui_files:
            self.text(f"找不到 UI 資料夾，介面先用色塊顯示：{UI_DIR}", WIDTH // 2, 650, 15, (255, 150, 150), "center")

    def draw_rules(self):
        self.title("遊戲說明")
        self.button(WIDTH // 2 - 230, 85, 220, 45, "21 點說明", lambda: setattr(self, "rule_tab", "bj"),
                    BTN_GREEN if self.rule_tab == "bj" else BTN_GRAY)
        self.button(WIDTH // 2 + 10, 85, 220, 45, "抽鬼牌說明", lambda: setattr(self, "rule_tab", "om"),
                    BTN_GREEN if self.rule_tab == "om" else BTN_GRAY)
        self.panel(60, 150, WIDTH - 120, 470)
        y = 170
        for line, color in RULES[self.rule_tab]:
            self.text(line, 85, y, 21, color)
            y += 30
        self.button(WIDTH // 2 - 100, 640, 200, 50, "返回主選單", lambda: self.go("menu"), BTN_GRAY)

    def open_picker(self, mode):
        if mode != self.pick_mode:
            self.picked = []
        self.pick_mode = mode
        self.picked = [n for n in self.picked if n in self.players]
        self.go("bj_players")

    def draw_bj_players(self):
        game = "21 點" if self.pick_mode == "bj" else "抽鬼牌"
        self.title(f"{game} - 選擇玩家")
        self.text(f"玩家名單 ({len(self.players)}/{MAX_PLAYERS})　點名字選擇參加的玩家，最多 {MAX_TABLE} 位"
                  f"（已選 {len(self.picked)} 位）", 140, 85, 22, YELLOW)
        names = list(self.players.keys())
        if not names:
            self.text("目前沒有玩家，請先建立新玩家", 140, 130, 24, WHITE)
        for i, name in enumerate(names):
            p = self.players[name]
            y = 125 + i * 52
            chosen = name in self.picked
            tag = f"[{self.picked.index(name) + 1}] " if chosen else ""
            self.button(140, y, 560, 44, f"{tag}{name}  點數 {p['points']}  加點 {p['refills']} 次",
                        lambda n=name: self.select_player(n), BTN_GREEN if chosen else BTN_BLUE, 22)
            self.button(715, y, 90, 44, "刪除", lambda n=name: self.ask_delete(n), BTN_RED, 22)

        self.button(900, 125, 240, 55, "建立新玩家", self.new_player, BTN_GREEN)
        self.button(900, 195, 240, 55, "前三名排行", lambda: setattr(self, "overlay", "top3"), BTN_GOLD)
        self.button(900, 265, 240, 55, "戰績統計", lambda: self.open_stats("bj_players"), BTN_BLUE)
        self.button(900, 335, 240, 55, "返回主選單", lambda: self.go("menu"), BTN_GRAY)
        n = len(self.picked)
        if n:
            label = f"開始 21 點（{n} 人）" if self.pick_mode == "bj" else f"下一步（{n} 人）"
            self.button(900, 425, 240, 65, label, self.start_picked, BTN_GOLD, 26)
        else:
            self.button(900, 425, 240, 65, "請先選玩家", lambda: None, BTN_GRAY, 24)
        # 最下方一次只放一行小字：提示訊息 > 讀檔錯誤 > 記錄檔路徑
        if self.message:
            self.text(self.message, 40, 658, 20, YELLOW)
        elif LOAD_ERROR:
            self.footer(LOAD_ERROR, (255, 150, 150))
        else:
            self.footer("玩家記錄存在這個瀏覽器裡（換電腦或清除瀏覽資料就會重來）" if IS_WEB else f"記錄檔：{PLAYER_FILE}")

        if self.overlay == "top3":
            self.draw_top3()
        elif self.overlay == "delete":
            self.draw_confirm_delete()

    def select_player(self, name):
        # 點一下選取、再點一下取消
        if name in self.picked:
            self.picked.remove(name)
            self.message = ""
        elif len(self.picked) >= MAX_TABLE:
            self.message = f"一桌最多 {MAX_TABLE} 位玩家，請先取消一位。"
        else:
            self.picked.append(name)
            self.message = ""

    def start_picked(self):
        if self.pick_mode == "bj":
            self.bj_names = list(self.picked)
            self.start_bet_round()
        else:
            self.om_names = list(self.picked)
            room = MAX_TABLE - len(self.om_names)
            self.om_ai_count = min(room, max(1, 2 - len(self.om_names))) if room else 0
            self.go("om_setup")

    def ask_delete(self, name):
        self.delete_target = name
        self.overlay = "delete"

    def new_player(self):
        if len(self.players) >= MAX_PLAYERS:
            self.message = f"記錄已滿 {MAX_PLAYERS} 名，請先按玩家旁的「刪除」刪掉一位才能新增。"
            return
        self.input_text = ""
        self.ime_text = ""
        self.go("bj_newname")
        # 告訴輸入法選字框要出現在輸入框下方
        pygame.key.set_text_input_rect(pygame.Rect(WIDTH // 2 - 220, 300, 440, 10))

    def draw_top3(self):
        self.buttons = []
        self.panel(0, 0, WIDTH, HEIGHT, 120)
        x, y, w, h = WIDTH // 2 - 300, 150, 600, 400
        self.popup_frame("popup_top3", x, y, w, h)
        self.text("點數排行榜 (前三名)", WIDTH // 2, y + 10, 32, GOLD, "center")
        ranking = sorted(self.players.items(), key=lambda kv: kv[1]["points"], reverse=True)
        if not ranking:
            self.text("目前沒有玩家", WIDTH // 2, y + 120, 24, WHITE, "center")
        medal_colors = [(255, 215, 0), (200, 200, 210), (205, 127, 50)]
        for i, (name, p) in enumerate(ranking[:3]):
            yy = y + 95 + i * 75
            medal = self.ui(f"medal_{i + 1}")
            if medal is not None:
                self.screen.blit(medal, (x + 35, yy + 2))
            else:
                pygame.draw.circle(self.screen, medal_colors[i], (x + 55, yy + 22), 20)
                self.text(str(i + 1), x + 55, yy + 8, 24, BLACK, "center")
            self.text(f"{name} 點數 {p['points']}", x + 95, yy, 26, WHITE)
            self.text(f"加點 {p['refills']} 次，共加了 {p['refills'] * REFILL_POINTS} 點", x + 95, yy + 32, 20, YELLOW)
        self.button(WIDTH // 2 - 80, y + h - 70, 160, 50, "關閉", lambda: setattr(self, "overlay", None), BTN_GRAY)

    def input_box(self, name, box, border):
        img = self.ui(name)
        if img is not None:
            self.screen.blit(img, (box.x, box.y))
        else:
            pygame.draw.rect(self.screen, CREAM, box, border_radius=8)
            if border:
                pygame.draw.rect(self.screen, GOLD, box, 3, border_radius=8)

    def popup_frame(self, name, x, y, w, h):
        img = self.ui_sized(name, w, h, [name], border=30)
        if img is not None:
            self.screen.blit(img, (x, y))
        else:
            pygame.draw.rect(self.screen, TABLE_DARK, (x, y, w, h), border_radius=14)
            pygame.draw.rect(self.screen, GOLD, (x, y, w, h), 3, border_radius=14)

    def draw_confirm_delete(self):
        self.buttons = []
        self.panel(0, 0, WIDTH, HEIGHT, 120)
        x, y, w, h = WIDTH // 2 - 250, 240, 500, 220
        self.popup_frame("popup_confirm", x, y, w, h)
        self.text("刪除玩家", WIDTH // 2, y + 12, 26, GOLD, "center")
        self.text(f"確定要刪除「{self.delete_target}」嗎？", WIDTH // 2, y + 76, 28, WHITE, "center")
        self.button(x + 60, y + 130, 160, 55, "確定刪除", self.do_delete, BTN_RED)
        self.button(x + 280, y + 130, 160, 55, "取消", lambda: setattr(self, "overlay", None), BTN_GRAY)

    def do_delete(self):
        name = self.delete_target
        self.players.pop(name, None)
        if name in self.picked:
            self.picked.remove(name)
        save_players(self.players)
        self.overlay = None
        self.message = f"已刪除玩家「{name}」"

    def draw_bj_newname(self):
        self.title("建立新玩家")
        self.text("請輸入新玩家名字 (最多 10 個字，按 Enter 確定)", WIDTH // 2, 180, 26, WHITE, "center")
        box = pygame.Rect(WIDTH // 2 - 220, 240, 440, 60)
        self.input_box("input_440x60", box, True)
        cursor = "|" if pygame.time.get_ticks() // 500 % 2 == 0 else ""
        self.text(self.input_text, box.x + 15, box.y + 12, 28, BLACK)
        x = box.x + 15 + self.font(28).size(self.input_text)[0]
        if self.ime_text:
            # 輸入法組字中的文字用灰色加底線顯示
            w = self.font(28).size(self.ime_text)[0]
            self.text(self.ime_text, x, box.y + 12, 28, GRAY)
            pygame.draw.line(self.screen, GRAY, (x, box.y + 46), (x + w, box.y + 46), 2)
            x += w
        self.text(cursor, x, box.y + 12, 28, BLACK)
        if IS_WEB:
            self.hotspot(box, self.ask_name_web, "namebox")
            self.button(WIDTH // 2 + 235, 243, 190, 54, "打中文點這裡", self.ask_name_web, BTN_GOLD, 22)
            self.text("要打中文請按「打中文點這裡」，會跳出輸入框", WIDTH // 2, 520, 18, (190, 220, 200), "center")
        else:
            self.text("可以直接用中文輸入法打字，選好字後按 Enter 確定", WIDTH // 2, 520, 18, (190, 220, 200), "center")
        self.text(f"起始點數 {START_POINTS}", WIDTH // 2, 320, 22, YELLOW, "center")
        self.button(WIDTH // 2 - 220, 380, 200, 55, "確定", self.confirm_new_player, BTN_GREEN)
        self.button(WIDTH // 2 + 20, 380, 200, 55, "取消", lambda: self.go("bj_players"), BTN_GRAY)
        if self.message:
            self.text(self.message, WIDTH // 2, 470, 22, YELLOW, "center")

    def ask_name_web(self):
        try:
            s = platform.window.prompt("請輸入新玩家名字（最多 10 個字）", self.input_text)
        except Exception:
            s = None
        if s is None:
            return
        s = str(s).strip()
        if s and s not in ("null", "undefined", "None"):
            self.input_text = s[:10]
            self.ime_text = ""

    def confirm_new_player(self):
        name = self.input_text.strip()
        if not name:
            self.message = "名字不能是空白！"
        elif name in self.players:
            self.message = "這個名字已經有人用了，請換一個。"
        else:
            self.players[name] = {"points": START_POINTS, "refills": 0, "stats": new_stats()}
            save_players(self.players)
            if name not in self.picked and len(self.picked) < MAX_TABLE:
                self.picked.append(name)
            self.go("bj_players")
            self.message = f"已建立玩家「{name}」並自動選取"

    def start_bet_round(self):
        self.bets = {}
        self.bet_idx = 0
        self.bj_name = self.bj_names[0]
        self.bet = 0
        self.go("bj_bet")

    def confirm_bet(self):
        self.bets[self.bj_name] = self.bet
        self.bet_idx += 1
        if self.bet_idx < len(self.bj_names):
            self.bj_name = self.bj_names[self.bet_idx]
            self.bet = 0
        else:
            self.start_blackjack()

    def draw_bj_bet(self):
        p = self.players[self.bj_name]
        n = len(self.bj_names)
        self.title("21 點 - 下注" + (f"（第 {self.bet_idx + 1} / {n} 位）" if n > 1 else ""))
        self.text(f"玩家：{self.bj_name}  目前點數：{p['points']}  加點 {p['refills']} 次",
                  WIDTH // 2, 100, 28, WHITE, "center")

        if p["points"] <= 0:
            self.text("你的點數用完了！", WIDTH // 2, 150, 24, YELLOW, "center")
            self.button(WIDTH // 2 - 110, 185, 220, 50, f"加 {REFILL_POINTS} 點", self.refill, BTN_GOLD)

        self.panel(WIDTH // 2 - 350, 260, 700, 260)
        self.text("要下注嗎？可以下 0（不下注）到全部點數", WIDTH // 2, 280, 24, WHITE, "center")
        box = pygame.Rect(WIDTH // 2 - 150, 325, 300, 60)
        self.input_box("input_300x60", box, False)
        self.text(str(self.bet), WIDTH // 2, 335, 34, BLACK, "center")
        self.text("(也可以直接用鍵盤輸入數字)", WIDTH // 2, 392, 18, YELLOW, "center")
        steps = [("-100", -100), ("-10", -10), ("+10", 10), ("+100", 100)]
        for i, (label, d) in enumerate(steps):
            self.button(WIDTH // 2 - 320 + i * 110, 430, 100, 50, label, lambda d=d: self.change_bet(d), BTN_BLUE)
        self.button(WIDTH // 2 + 130, 430, 95, 50, "全押", lambda: self.set_bet(p["points"]), BTN_RED)
        self.button(WIDTH // 2 + 235, 430, 95, 50, "歸零", lambda: self.set_bet(0), BTN_GRAY)

        last = self.bet_idx == n - 1
        if last:
            label = "開始遊戲（不下注）" if self.bet == 0 else f"下注 {self.bet} 點並開始"
        else:
            label = "不下注，換下一位" if self.bet == 0 else f"下注 {self.bet} 點，換下一位"
        self.button(WIDTH // 2 - 160, 560, 320, 60, label, self.confirm_bet, BTN_GREEN, 26)
        self.button(WIDTH // 2 - 100, 640, 200, 48, "返回玩家選單", lambda: self.go("bj_players"), BTN_GRAY, 22)

    def set_bet(self, value):
        self.bet = max(0, min(value, self.players[self.bj_name]["points"]))

    def change_bet(self, d):
        self.set_bet(self.bet + d)

    def refill(self):
        p = self.players[self.bj_name]
        p["points"] += REFILL_POINTS
        p["refills"] += 1
        save_players(self.players)

    # ---------------- 21 點（最多 4 位玩家對戰電腦莊家） ----------------
    def bj_slots(self, i, count):
        """第 i 位玩家的手牌位置：畫面寬度平分給每位玩家。"""
        w = WIDTH // len(self.bj_hands)
        xs = spread(count, i * w + 10, w - 20, CARD_W)
        return [(x + CARD_W / 2, BJ_HAND_Y + CARD_H / 2, 0) for x in xs]

    @staticmethod
    def dealer_slots(count):
        xs = spread(count, 60, WIDTH - 120, CARD_W)
        return [(x + CARD_W / 2, 110 + CARD_H / 2, 0) for x in xs]

    def bj_deal_to(self, who, delay):
        """從牌堆發一張牌給 who（玩家編號，或 "dealer"），並加上飛牌動畫。"""
        card = self.deck.pop()
        if who == "dealer":
            self.dealer_hand.append(card)
            dst = self.dealer_slots(len(self.dealer_hand))[-1]
        else:
            cards = self.bj_hands[who]["cards"]
            cards.append(card)
            dst = self.bj_slots(who, len(cards))[-1]
        self.add_anim(card, DECK_POS, dst, delay, face=True)
        return card

    def start_blackjack(self):
        self.deck = list(range(1, 53))
        random.shuffle(self.deck)
        self.bj_hands = [{"name": n, "cards": [], "bet": self.bets.get(n, 0), "done": False,
                          "result": "", "money": ""} for n in self.bj_names]
        self.dealer_hand = []
        self.bj_over = False
        self.bj_result = ""
        self.go("bj_play")
        self.anims, self.timers = [], []
        k = 0
        for _ in range(2):
            for i in range(len(self.bj_hands)):
                self.bj_deal_to(i, k * DEAL_GAP)
                k += 1
            self.bj_deal_to("dealer", k * DEAL_GAP)
            k += 1
        # 開局就 21 點（或以上）的玩家不用再選擇
        for h in self.bj_hands:
            if calculate_score(h["cards"]) >= 21:
                h["done"] = True
        self.bj_turn = -1
        self.bj_next_turn()

    def bj_next_turn(self):
        for i in range(self.bj_turn + 1, len(self.bj_hands)):
            if not self.bj_hands[i]["done"]:
                self.bj_turn = i
                return
        self.bj_turn = len(self.bj_hands)
        self.finish_blackjack()

    def hit(self):
        h = self.bj_hands[self.bj_turn]
        self.bj_deal_to(self.bj_turn, 0)
        if calculate_score(h["cards"]) >= 21:
            h["done"] = True
            self.bj_next_turn()

    def stand(self):
        self.bj_hands[self.bj_turn]["done"] = True
        self.bj_next_turn()

    def finish_blackjack(self):
        self.bj_over = True
        # 只要還有人沒爆牌，莊家點數小於 17 就一直補牌
        delay = self.anim_left() + 300
        anyone_alive = any(calculate_score(h["cards"]) <= 21 for h in self.bj_hands)
        while anyone_alive and calculate_score(self.dealer_hand) < 17:
            self.bj_deal_to("dealer", delay)
            delay += 450
        dealer_score = calculate_score(self.dealer_hand)
        self.bj_result = "莊家爆牌了！" if dealer_score > 21 else f"莊家 {dealer_score} 點"

        outcomes = []
        for h in self.bj_hands:
            user_score = calculate_score(h["cards"])
            behind = 0
            if user_score > 21:
                result, h["result"] = "lose", "爆牌，輸了"
            elif dealer_score > 21:
                result, h["result"] = "win", "莊家爆牌，贏了！"
            elif user_score > dealer_score:
                result, h["result"] = "win", "贏過莊家！"
            elif user_score < dealer_score:
                result, h["result"] = "behind", "莊家點數較高"
                behind = dealer_score - user_score
            else:
                result, h["result"] = "push", "平手 (Push)"
            outcomes.append(result)

            p = self.players[h["name"]]
            stats = p.setdefault("stats", new_stats())
            stats["bj_games"] += 1
            stats["bj_wins" if result == "win" else "bj_pushes" if result == "push" else "bj_losses"] += 1
            bet = h["bet"]
            if bet == 0:
                h["money"] = "沒有下注，點數不變"
            elif result == "win":
                p["points"] += bet
                h["money"] = f"贏得 {bet} 點"
            elif result == "lose":
                p["points"] -= bet
                h["money"] = f"輸掉 {bet} 點"
            elif result == "behind":
                rate = behind_rate(behind)
                loss = int(bet * rate + 0.5)
                p["points"] -= loss
                h["money"] = f"落後 {behind} 點，扣 {int(rate * 100)}%：-{loss}"
            else:
                h["money"] = "平手，退回下注"
        save_players(self.players)

        # 等牌都發完再播放歡呼或嘆氣
        if "win" in outcomes:
            sound = "win"
        elif "lose" in outcomes or "behind" in outcomes:
            sound = "lose"
        else:
            sound = "push"
        self.later(delay, lambda: self.play_sound(sound))

    def draw_bj_play(self):
        n = len(self.bj_hands)
        self.text(f"21 點｜{n} 位玩家對戰莊家", 30, 15, 24, WHITE)
        self.text("21 點", WIDTH - 30, 10, 34, GOLD, "right")
        busy = bool(self.anims)
        hidden = self.flying()

        # 牌堆
        if self.deck:
            self.blit_card(0, *DECK_POS, face_up=False)
        # 莊家
        self.text(f"莊家手牌 (總分：{calculate_score(self.dealer_hand)})", WIDTH // 2, 70, 26, YELLOW, "center")
        for c, slot in zip(self.dealer_hand, self.dealer_slots(len(self.dealer_hand))):
            if c not in hidden:
                self.blit_card(c, *slot)

        # 中間的提示
        hint = None
        if not self.bj_over:
            hint = f"輪到【{self.bj_hands[self.bj_turn]['name']}】：補牌或停牌"
        elif not busy:
            hint = f"本局結束：{self.bj_result}"
        if hint:
            hw = max(520, self.font(28).size(hint)[0] + 80)
            self.panel(WIDTH // 2 - hw // 2, 250, hw, 56, name="panel_msg")
            self.text(hint, WIDTH // 2, 260, 28, YELLOW, "center")

        # 每位玩家一個區塊
        w = WIDTH // n
        for i, h in enumerate(self.bj_hands):
            x0 = i * w
            if not self.bj_over and i == self.bj_turn:
                pygame.draw.rect(self.screen, GOLD, (x0 + 6, BJ_HAND_Y - 66, w - 12, CARD_H + 150), 3, border_radius=12)
            p = self.players[h["name"]]
            self.text(f"{h['name']}　點數 {p['points']}", x0 + w // 2, BJ_HAND_Y - 58, 22, WHITE, "center")
            self.text(f"下注 {h['bet']}　總分 {calculate_score(h['cards'])}", x0 + w // 2, BJ_HAND_Y - 31, 20, YELLOW, "center")
            for c, slot in zip(h["cards"], self.bj_slots(i, len(h["cards"]))):
                if c not in hidden:
                    self.blit_card(c, *slot)
            if self.bj_over and not busy:
                self.text(h["result"], x0 + w // 2, BJ_HAND_Y + CARD_H + 8, 22, YELLOW, "center")
                self.text(h["money"], x0 + w // 2, BJ_HAND_Y + CARD_H + 36, 18 if n > 2 else 20, WHITE, "center")

        if busy:
            return
        if not self.bj_over:
            self.button(WIDTH // 2 - 230, 640, 200, 60, "補牌", self.hit, BTN_GREEN, 28)
            self.button(WIDTH // 2 + 30, 640, 200, 60, "停牌", self.stand, BTN_RED, 28)
        else:
            self.button(WIDTH // 2 - 340, 640, 210, 60, "再玩一局", self.start_bet_round, BTN_GREEN)
            self.button(WIDTH // 2 - 105, 640, 210, 60, "換玩家", lambda: self.open_picker("bj"), BTN_BLUE)
            self.button(WIDTH // 2 + 130, 640, 210, 60, "主選單", lambda: self.go("menu"), BTN_GRAY)

    # ---------------- 抽鬼牌（最多 4 人圍成一桌） ----------------
    def draw_om_setup(self):
        self.title("抽鬼牌 - 設定")
        humans = len(self.om_names)
        self.text(f"真人玩家（{humans} 位）", WIDTH // 2, 110, 28, WHITE, "center")
        self.text("、".join(self.om_names), WIDTH // 2, 152, 26, YELLOW, "center")
        room = MAX_TABLE - humans
        if room == 0:
            self.text(f"{MAX_TABLE} 位真人已坐滿一桌，不加入電腦", WIDTH // 2, 250, 26, YELLOW, "center")
        else:
            self.text("要加入幾位電腦玩家？", WIDTH // 2, 215, 26, WHITE, "center")
            choices = list(range(max(0, 2 - humans), room + 1))
            x0 = WIDTH // 2 - (len(choices) * 130 - 20) // 2
            for k, c in enumerate(choices):
                self.button(x0 + k * 130, 260, 110, 60, f"{c} 位", lambda c=c: setattr(self, "om_ai_count", c),
                            BTN_GREEN if self.om_ai_count == c else BTN_GRAY, 26)
        total = humans + self.om_ai_count
        self.text(f"總共 {total} 人圍成一桌。名次會換算成點數存檔（電腦不計分）",
                  WIDTH // 2, 355, 22, (190, 220, 200), "center")
        self.button(WIDTH // 2 - 150, 420, 300, 65, "開始遊戲", self.start_old_maid, BTN_GOLD, 28)
        self.button(WIDTH // 2 - 100, 510, 200, 50, "返回選擇玩家", lambda: self.open_picker("om"), BTN_GRAY, 22)
        self.button(WIDTH // 2 - 100, 575, 200, 50, "返回主選單", lambda: self.go("menu"), BTN_GRAY, 22)

    def start_old_maid(self):
        self.om_players = [{"name": n, "pname": n, "is_ai": False, "hand": []} for n in self.om_names]
        for k in range(self.om_ai_count):
            name = "電腦" if self.om_ai_count == 1 else f"電腦{k + 1}"
            self.om_players.append({"name": name, "pname": None, "is_ai": True, "hand": []})
        self.om_multi = len(self.om_names) >= 2

        deck = list(range(1, 53)) + [JOKER]
        random.shuffle(deck)
        for i, card in enumerate(deck):
            self.om_players[i % len(self.om_players)]["hand"].append(card)

        self.om_msgs = ["發牌完成，各自丟掉成對的牌："]
        for p in self.om_players:
            pairs = len(discard_pairs(p["hand"])) // 2
            self.om_msgs.append(f"{p['name']} 丟掉了 {pairs} 對")
        self.om_finished = []
        self.check_finished(self.om_players)
        self.om_current = 0
        self.om_view = 0            # 坐在畫面下方的是哪一位真人玩家
        self.om_drawn = None
        self.om_phase = "intro"
        self.om_settled = False
        self.om_result_lines = []
        self.go("om_play")
        self.anims, self.timers = [], []
        # 發牌動畫：牌從桌子中間輪流飛到每個人面前
        layouts = []
        for i in range(len(self.om_players)):
            disp = self.om_display(i)
            layouts.append(list(zip(disp, self.seat_slots(self.om_seat(i), len(disp)))))
        k = 0
        for r in range(max(len(x) for x in layouts)):
            for lay in layouts:
                if r < len(lay):
                    card, slot = lay[r]
                    self.add_anim(card, PILE_POS, slot, k * 30, sound="deal" if k % 3 == 0 else None)
                    k += 1

    def check_finished(self, plist):
        for pl in plist:
            if not pl["hand"] and pl not in self.om_finished:
                self.om_finished.append(pl)
                self.om_msgs.append(f"{pl['name']} 的手牌出完了，安全過關！")

    def om_active(self):
        return [p for p in self.om_players if p["hand"]]

    # 座位：照人數決定每個人坐哪一邊；畫面下方永遠是目前看螢幕的真人玩家
    SEAT_LAYOUT = {2: ("bottom", "top"), 3: ("bottom", "left", "right"), 4: ("bottom", "left", "top", "right")}

    def om_seat(self, i):
        n = len(self.om_players)
        return self.SEAT_LAYOUT[n][(i - self.om_view) % n]

    @staticmethod
    def seat_slots(seat, count):
        # 位置對齊背景 bg_oldmaid 上下兩個虛線框；左右兩邊在橢圓桌的兩側
        if seat == "bottom":
            return [(x + CARD_W / 2, 518, 0) for x in spread(count, 200, 880, CARD_W)]
        if seat == "top":
            return [(x + CARD_W / 2, 188, 0) for x in spread(count, 270, 740, CARD_W)]
        ys = spread(count, 202, 320, CARD_W)       # 左右兩邊的牌轉 90 度，直的排
        if seat == "left":
            return [(122, y + CARD_W / 2, 90) for y in ys]
        return [(WIDTH - 122, y + CARD_W / 2, -90) for y in ys]

    def om_face_up(self, i):
        if self.om_phase == "over":
            return True
        p = self.om_players[i]
        if p["is_ai"] or self.om_seat(i) != "bottom":
            return False
        return not self.om_multi or self.om_phase in ("pick", "after")

    def om_display(self, i):
        hand = self.om_players[i]["hand"]
        return sorted(hand, key=sort_key) if self.om_face_up(i) else list(hand)

    def om_begin_turn(self):
        if len(self.om_active()) <= 1:
            self.om_phase = "over"
            self.om_settle()
            return
        n = len(self.om_players)
        while not self.om_players[self.om_current]["hand"]:
            self.om_current = (self.om_current + 1) % n
        # 每回合把其他人的手牌洗亂，讓位置透露不出是哪張牌
        for j, p in enumerate(self.om_players):
            if j != self.om_current:
                random.shuffle(p["hand"])
        self.om_msgs = []
        self.om_drawn = None

        player = self.om_players[self.om_current]
        if not player["is_ai"]:
            self.om_view = self.om_current
        if player["is_ai"]:
            self.ai_draw(player)
            self.om_phase = "ai"
        elif self.om_multi:
            self.om_phase = "cover"
        else:
            self.om_phase = "pick"

    def om_next_turn(self):
        self.om_current = (self.om_current + 1) % len(self.om_players)
        self.om_begin_turn()

    def om_transfer(self, j, card):
        """目前的玩家從第 j 位玩家手中抽走 card，加上飛牌與丟牌動畫，回傳配對丟掉的牌。"""
        cur = self.om_current
        player, target = self.om_players[cur], self.om_players[j]
        src_disp = self.om_display(j)
        src = self.seat_slots(self.om_seat(j), len(src_disp))[src_disp.index(card)]
        target["hand"].remove(card)
        player["hand"].append(card)
        disp = self.om_display(cur)
        slots = self.seat_slots(self.om_seat(cur), len(disp))
        dst = slots[disp.index(card)]
        self.add_anim(card, src, dst)
        dropped = discard_pairs(player["hand"])
        for c in dropped:
            if c == card:
                self.add_anim(c, dst, PILE_POS, ANIM_MS, face=True, hide=False, sound=None)
            else:
                self.add_anim(c, slots[disp.index(c)], PILE_POS, ANIM_MS, face=True, hide=False, wait=True, sound=None)
        if dropped:
            self.later(ANIM_MS, lambda: self.play_sound("pair"))
        return dropped

    def ai_draw(self, player):
        others = [j for j, p in enumerate(self.om_players) if j != self.om_current and p["hand"]]
        j = random.choice(others)
        target = self.om_players[j]
        disp = self.om_display(j)
        pick = random.randint(0, len(disp) - 1)
        card = disp[pick]
        self.om_msgs.append(f"{player['name']} 從 {target['name']} 手中抽走了第 {pick + 1} 張牌")
        if not self.om_multi and not target["is_ai"]:
            self.om_msgs.append(f"被抽走的是：{format_card(card)}")
        dropped = self.om_transfer(j, card)
        if dropped:
            self.om_msgs.append(f"{player['name']} 配對成功，丟掉 {'、'.join(format_card(c) for c in dropped)}")
        self.check_finished([player, target])

    def human_pick(self, j, k):
        player = self.om_players[self.om_current]
        target = self.om_players[j]
        card = self.om_display(j)[k]
        self.om_drawn = card
        self.om_msgs.append(f"你從 {target['name']} 手中抽到了：{format_card(card)}")
        dropped = self.om_transfer(j, card)
        if dropped:
            self.om_msgs.append(f"配對成功！丟掉 {'、'.join(format_card(c) for c in dropped)}")
        elif card == JOKER:
            self.om_msgs.append("抽到鬼牌了！")
            self.later(ANIM_MS, lambda: self.play_sound("joker"))
        self.check_finished([player, target])
        self.om_phase = "after"

    def om_settle(self):
        """遊戲結束：依名次加減點數、記錄戰績並存檔（只算真人玩家）。"""
        if self.om_settled:
            return
        self.om_settled = True
        loser = self.om_active()[0]
        lines = []
        for rank, pl in enumerate(self.om_finished):
            delta = OM_REWARDS[rank] if rank < len(OM_REWARDS) else 0
            note = ""
            if pl["pname"] in self.players:
                p = self.players[pl["pname"]]
                p["points"] += delta
                stats = p.setdefault("stats", new_stats())
                stats["om_games"] += 1
                if rank == 0:
                    stats["om_first"] += 1
                note = f"　+{delta} 點"
            lines.append(f"第 {rank + 1} 名：{pl['name']}{note}")
        note = ""
        if loser["pname"] in self.players:
            p = self.players[loser["pname"]]
            before = p["points"]
            p["points"] = max(0, before - OM_PENALTY)
            stats = p.setdefault("stats", new_stats())
            stats["om_games"] += 1
            stats["om_joker"] += 1
            note = f"　{p['points'] - before} 點"
        lines.append(f"{loser['name']} 手上留著鬼牌，輸了！{note}")
        self.om_result_lines = lines
        save_players(self.players)
        sound = "win" if loser["is_ai"] else "lose"
        self.later(self.anim_left(), lambda: self.play_sound(sound))

    def draw_seat(self, i, hidden):
        p = self.om_players[i]
        seat = self.om_seat(i)
        face = self.om_face_up(i)
        disp = self.om_display(i)
        for c, slot in zip(disp, self.seat_slots(seat, len(disp))):
            if c in hidden:
                continue
            hl = face and c == self.om_drawn and i == self.om_current and self.om_phase == "after"
            self.blit_card(c, *slot, face_up=face, highlight=hl)
        tag = "電腦" if p["is_ai"] else "真人"
        if p["hand"]:
            state = f"{len(p['hand'])} 張"
        else:
            state = f"第 {self.om_finished.index(p) + 1} 名過關" if p in self.om_finished else "已出完"
        current = i == self.om_current and self.om_phase not in ("intro", "over")
        if seat in ("bottom", "top"):
            txt = f"{p['name']}（{tag}）{state}"
            y = 594 if seat == "bottom" else 90
            tw = self.font(20).size(txt)[0]
            self.name_tag(WIDTH // 2 - tw // 2 - 16, y - 5, tw + 32, 34, current)
            self.text(txt, WIDTH // 2, y, 20, WHITE, "center")
        else:
            x = 70 if seat == "left" else WIDTH - 70
            align = "left" if seat == "left" else "right"
            tw = max(self.font(18).size(p["name"])[0], self.font(16).size(f"{tag}・{state}")[0])
            rx = x - 10 if seat == "left" else x - tw - 10
            self.name_tag(rx, 138, tw + 20, 56, current)
            self.text(p["name"], x, 143, 18, WHITE, align)
            self.text(f"{tag}・{state}", x, 168, 16, YELLOW, align)

    def name_tag(self, x, y, w, h, current):
        """座位名牌：輪到的人用金色（status_*_current），其他人用深色。"""
        name = "status_4p_current" if current else "status_4p"
        img = self.ui_sized(name, w, h, [name], border=14)
        if img is not None:
            self.screen.blit(img, (x, y))
        else:
            pygame.draw.rect(self.screen, BTN_GOLD if current else TABLE_DARK, (x, y, w, h), border_radius=12)

    def draw_om_play(self):
        player = self.om_players[self.om_current]
        phase = self.om_phase
        hidden = self.flying()
        for i in range(len(self.om_players)):
            self.draw_seat(i, hidden)

        if phase == "intro":
            self.msg_panel(self.om_msgs, "開始遊戲", self.om_begin_turn, BTN_GOLD)

        elif phase == "cover":
            self.panel(150, 200, 980, 320, 225, name="panel_cover")
            self.text(f"輪到【{player['name']}】", WIDTH // 2, 250, 40, GOLD, "center")
            self.text("請其他人不要看螢幕", WIDTH // 2, 320, 26, WHITE, "center")
            self.button(WIDTH // 2 - 120, 400, 240, 65, "顯示手牌", lambda: setattr(self, "om_phase", "pick"), BTN_GREEN, 28)

        elif phase == "pick":
            self.panel(270, 322, 740, 60, 150, name="panel_msg")
            self.text(f"{player['name']}：點任何一位對手的牌來抽一張", WIDTH // 2, 337, 26, YELLOW, "center")
            for j, p in enumerate(self.om_players):
                if j == self.om_current or not p["hand"]:
                    continue
                slots = self.seat_slots(self.om_seat(j), len(p["hand"]))
                for k, slot in enumerate(slots):
                    self.hotspot(self.slot_rect(slot), lambda j=j, k=k: self.human_pick(j, k), f"card{j}-{k}")

        elif phase == "after":
            label = "隱藏手牌，換下一位" if self.om_multi else "繼續"
            self.msg_panel(self.om_msgs, label, self.om_next_turn, BTN_GREEN)

        elif phase == "ai":
            self.msg_panel([f"【{player['name']} 的回合】"] + self.om_msgs, "繼續", self.om_next_turn, BTN_GREEN)

        elif phase == "over":
            x, y, w, h = 230, 145, 820, 430
            self.panel(x, y, w, h, name="panel_over")
            self.text("最終結果", WIDTH // 2, y + 22, 34, GOLD, "center")
            for k, line in enumerate(self.om_result_lines):
                last = k == len(self.om_result_lines) - 1
                self.text(line, WIDTH // 2, y + 85 + k * 42, 26 if last else 24, YELLOW if last else WHITE, "center")
            self.button(WIDTH // 2 - 340, y + h - 88, 210, 60, "再玩一次", lambda: self.go("om_setup"), BTN_GREEN)
            self.button(WIDTH // 2 - 105, y + h - 88, 210, 60, "換玩家", lambda: self.open_picker("om"), BTN_BLUE)
            self.button(WIDTH // 2 + 130, y + h - 88, 210, 60, "主選單", lambda: self.go("menu"), BTN_GRAY)

    def msg_panel(self, lines, label, action, color):
        """桌子中間（上下兩排牌之間）的訊息面板：左邊是訊息，右邊是按鈕。"""
        x, y, w, h = 200, 262, 880, 180
        self.panel(x, y, w, h, name="panel_msg")
        cx = x + (w - 230) // 2
        top = y + (h - len(lines) * 27) // 2
        for k, m in enumerate(lines):
            color_k = GOLD if m.startswith("【") else YELLOW
            self.text(m, cx, top + k * 27, 20, color_k, "center")
        self.button(x + w - 230, y + (h - 60) // 2, 210, 60, label, action, color, 20 if len(label) > 6 else 24)

    # ---------------- 戰績統計 ----------------
    def open_stats(self, back):
        self.stats_return = back
        self.go("stats")

    def draw_stats(self):
        self.title("戰績統計")
        self.panel(40, 85, WIDTH - 80, 500)
        cols = [("玩家", 60, "left"), ("點數", 330, "center"), ("21點局數", 430, "center"), ("勝", 520, "center"),
                ("負", 585, "center"), ("平", 650, "center"), ("勝率", 735, "center"), ("抽鬼牌局數", 860, "center"),
                ("第一名", 970, "center"), ("拿鬼牌", 1065, "center"), ("加點", 1160, "center")]
        for label, x, align in cols:
            self.text(label, x, 100, 20, YELLOW, align)
        pygame.draw.line(self.screen, GOLD, (55, 132), (WIDTH - 55, 132), 1)
        ranking = sorted(self.players.items(), key=lambda kv: kv[1]["points"], reverse=True)
        if not ranking:
            self.text("目前沒有玩家", WIDTH // 2, 200, 24, WHITE, "center")
        for i, (name, p) in enumerate(ranking):
            st = p.get("stats") or new_stats()
            games = st["bj_games"]
            rate = f"{st['bj_wins'] * 100 // games}%" if games else "-"
            values = [name, p["points"], games, st["bj_wins"], st["bj_losses"], st["bj_pushes"], rate,
                      st["om_games"], st["om_first"], st["om_joker"], p["refills"]]
            y = 145 + i * 44
            for k, ((label, x, align), v) in enumerate(zip(cols, values)):
                # 數字太長時縮小字體，避免蓋到隔壁欄
                room = 230 if k == 0 else 100
                size = 21
                while size > 12 and self.font(size).size(str(v))[0] > room:
                    size -= 1
                self.text(str(v), x, y + (21 - size) // 2, size, WHITE, align)
        self.text("21 點的「負」包含爆牌與點數比莊家低；抽鬼牌的「拿鬼牌」就是最後輸掉的次數。",
                  WIDTH // 2, 598, 16, (190, 220, 200), "center")
        back = "返回玩家選單" if self.stats_return == "bj_players" else "返回主選單"
        self.button(WIDTH // 2 - 100, 640, 200, 50, back, lambda: self.go(self.stats_return), BTN_GRAY)

    # ---------------- 背景音樂 ----------------
    def draw_music(self):
        self.title("背景音樂")
        per_page = 9
        if not self.audio_ok:
            self.text("這台電腦沒有可用的音效裝置，無法播放音樂與音效。", WIDTH // 2, 300, 26, YELLOW, "center")
        else:
            self.text(f"播放清單（共 {len(self.playlist)} 首）　清單的順序就是播放的順序", 100, 85, 20, YELLOW)
            if not self.playlist:
                self.text("music 資料夾裡還沒有音樂。", 100, 140, 24, WHITE)
                self.text("按下方的「匯入音樂」選擇 .mp3、.ogg、.wav 或 .flac 檔，", 100, 180, 20, WHITE)
                self.text("或是直接把檔案放進 music 資料夾，再按「重新掃描」。", 100, 210, 20, WHITE)
            pages = max(1, (len(self.playlist) + per_page - 1) // per_page)
            self.music_page = min(self.music_page, pages - 1)
            start = self.music_page * per_page
            for r, idx in enumerate(range(start, min(start + per_page, len(self.playlist)))):
                name = self.playlist[idx]
                y = 120 + r * 50
                playing = self.music_playing and name == self.music_file
                label = f"{idx + 1}. {name}"
                if self.font(20).size(label)[0] > 440:
                    while self.font(20).size(label + "…")[0] > 440:
                        label = label[:-1]
                    label += "…"
                self.button(100, y, 480, 42, label, lambda i=idx: self.music_play(i),
                            BTN_GREEN if playing else BTN_BLUE, 20)
                self.button(590, y, 80, 42, "上移", lambda i=idx: self.music_move(i, -1), BTN_GRAY, 20)
                self.button(680, y, 80, 42, "下移", lambda i=idx: self.music_move(i, 1), BTN_GRAY, 20)
                self.button(770, y, 80, 42, "刪除", lambda n=name: self.ask_music_delete(n), BTN_RED, 20)
            if pages > 1:
                self.button(100, 575, 120, 42, "上一頁", lambda: setattr(self, "music_page", max(0, self.music_page - 1)), BTN_GRAY, 20)
                self.text(f"{self.music_page + 1} / {pages}", 290, 584, 20, WHITE, "center")
                self.button(360, 575, 120, 42, "下一頁", lambda: setattr(self, "music_page", min(pages - 1, self.music_page + 1)), BTN_GRAY, 20)

            rx = 900
            self.button(rx, 120, 280, 52, "停止播放" if self.music_playing else "開始播放",
                        self.music_toggle, BTN_RED if self.music_playing else BTN_GREEN, 24)
            self.button(rx, 182, 135, 46, "上一首", lambda: self.music_step(-1), BTN_BLUE, 22)
            self.button(rx + 145, 182, 135, 46, "下一首", lambda: self.music_step(1), BTN_BLUE, 22)
            self.text("播放順序", rx, 245, 20, YELLOW)
            for k, mode in enumerate(MUSIC_MODES):
                self.button(rx, 275 + k * 52, 280, 44, mode, lambda m=mode: self.set_setting("mode", m),
                            BTN_GREEN if self.settings["mode"] == mode else BTN_GRAY, 22)
            vol = self.settings["volume"]
            self.text(f"音樂音量 {int(round(vol * 100))}%", rx, 438, 20, YELLOW)
            self.button(rx, 466, 135, 42, "－ 小聲", lambda: self.set_setting("volume", round(max(0.0, vol - 0.1), 1)), BTN_GRAY, 20)
            self.button(rx + 145, 466, 135, 42, "＋ 大聲", lambda: self.set_setting("volume", round(min(1.0, vol + 0.1), 1)), BTN_GRAY, 20)
            self.button(rx, 520, 280, 42, f"開啟遊戲自動播放：{'開' if self.settings['autoplay'] else '關'}",
                        lambda: self.set_setting("autoplay", not self.settings["autoplay"]), BTN_BLUE, 20)
            self.button(rx, 572, 280, 42, f"遊戲音效：{'開' if self.settings['sfx'] else '關'}",
                        lambda: self.set_setting("sfx", not self.settings["sfx"]), BTN_BLUE, 20)
            now = f"正在播放：{self.music_file}" if self.music_playing else "目前沒有播放音樂"
            if self.music_msg and pygame.time.get_ticks() > self.music_msg_until:
                self.music_msg = ""          # 訊息顯示 5 秒後自動消失
            color = (255, 150, 150) if self.music_msg and self.music_msg_error else YELLOW if self.music_msg else WHITE
            self.text(self.fit_text(self.music_msg or now, 20, 760), 100, 620, 20, color)
            self.button(390, 650, 160, 44, "匯入音樂", self.music_import, BTN_GREEN, 20)
        self.button(560, 650, 160, 44, "重新掃描", self.scan_music, BTN_GOLD, 20)
        self.button(730, 650, 160, 44, "返回主選單", lambda: self.go("menu"), BTN_GRAY, 20)
        if not IS_WEB:
            self.footer(f"音樂資料夾：{MUSIC_DIR}", max_w=330)
        if self.overlay == "music_delete":
            self.draw_music_delete()

    # ---------------- 對局中的小音樂控制 ----------------
    # 收起時：左下角一個音樂圖標；點開後：小面板（上一首／停止或播放／下一首）。
    # UI 資料夾裡有 music_mini_*.png 就用圖片，沒有就先用顏色畫（檔名與尺寸見素材清單「對局音樂小工具」）。
    MINI_ICON = pygame.Rect(20, 652, 48, 48)
    MINI_PANEL = pygame.Rect(20, 590, 275, 112)

    def toggle_music_mini(self):
        self.music_mini_open = not self.music_mini_open

    def mini_image(self, name, size, hover):
        """先找 name_hover.png（滑鼠移上），再找 name.png；尺寸不同就縮放成 size。"""
        for n in ([name + "_hover"] if hover else []) + [name]:
            img = self.ui(n)
            if img is not None:
                if img.get_size() != size:
                    key = ("mini", n, size)
                    if key not in self.ui_cache:
                        self.ui_cache[key] = pygame.transform.smoothscale(img, size)
                    img = self.ui_cache[key]
                return img
        return None

    def draw_music_icon(self, rect, active, hover):
        name = "music_mini_icon_playing" if active else "music_mini_icon"
        img = self.mini_image(name, rect.size, hover) or (self.mini_image("music_mini_icon", rect.size, hover) if active else None)
        if img is not None:
            self.screen.blit(img, rect.topleft)
            return
        # 先用顏色畫：圓形底＋線條音符（不依賴字型裡有沒有 ♪）
        cx, cy, r = rect.centerx, rect.centery, rect.w // 2
        pygame.draw.circle(self.screen, (25, 35, 70), (cx, cy), r)
        pygame.draw.circle(self.screen, (120, 230, 255) if hover else (72, 209, 245), (cx, cy), r, 3)
        c = GOLD if active else (200, 205, 215)
        k = rect.w / 48
        pygame.draw.circle(self.screen, c, (int(cx - 7 * k), int(cy + 9 * k)), max(2, int(5 * k)))
        pygame.draw.circle(self.screen, c, (int(cx + 8 * k), int(cy + 6 * k)), max(2, int(5 * k)))
        pygame.draw.line(self.screen, c, (cx - 3 * k, cy + 9 * k), (cx - 3 * k, cy - 11 * k), 3)
        pygame.draw.line(self.screen, c, (cx + 12 * k, cy + 6 * k), (cx + 12 * k, cy - 14 * k), 3)
        pygame.draw.line(self.screen, c, (cx - 3 * k, cy - 11 * k), (cx + 12 * k, cy - 14 * k), 4)

    def mini_button(self, rect, img_name, label, action, color, size=17):
        hover = rect.collidepoint(pygame.mouse.get_pos())
        img = self.mini_image(img_name, rect.size, hover)
        if img is not None:
            self.screen.blit(img, rect.topleft)          # 圖片上已經畫好圖示和字，程式不再寫字
        else:
            c = tuple(min(255, v + 35) for v in color) if hover else color
            pygame.draw.rect(self.screen, c, rect, border_radius=8)
            pygame.draw.rect(self.screen, (72, 209, 245), rect, 2, border_radius=8)
            th = self.font(size).get_height()
            self.text(label, rect.centerx, rect.y + (rect.h - th) // 2, size, WHITE, "center")
        self.buttons.append(Button(rect, label, action, color, always=True))

    def draw_music_mini(self):
        mouse = pygame.mouse.get_pos()
        if not self.music_mini_open:
            icon = self.MINI_ICON
            self.draw_music_icon(icon, self.music_playing, icon.collidepoint(mouse))
            self.buttons.append(Button(icon, "音樂", self.toggle_music_mini, None, always=True))
            return
        # 展開：左下角的小面板（高度控制在手牌下方，不會擋到自己的牌）
        x, y, w, h = self.MINI_PANEL
        bg = self.mini_image("music_mini_panel", (w, h), False)
        if bg is not None:
            self.screen.blit(bg, (x, y))
        else:
            shade = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(shade, (15, 22, 45, 225), (0, 0, w, h), border_radius=12)
            self.screen.blit(shade, (x, y))
            pygame.draw.rect(self.screen, (72, 209, 245), (x, y, w, h), 2, border_radius=12)
        small = pygame.Rect(x + 10, y + 6, 32, 32)
        self.draw_music_icon(small, self.music_playing, small.collidepoint(mouse))
        self.buttons.append(Button(small, "收起", self.toggle_music_mini, None, always=True))
        self.text("背景音樂", x + 50, y + 11, 17, YELLOW)
        close = pygame.Rect(x + w - 36, y + 7, 28, 28)
        self.mini_button(close, "music_mini_close", "×", self.toggle_music_mini, (60, 70, 95), 20)
        if self.playlist:
            song = os.path.splitext(self.music_file or self.playlist[0])[0]
            label = song if self.music_playing else f"（已停止）{song}"
            short = label
            while len(short) > 1 and self.font(16).size(short + "…")[0] > w - 28:
                short = short[:-1]
            if short != label:
                short += "…"
            self.text(short, x + 14, y + 42, 16, WHITE if self.music_playing else (190, 200, 215))
        else:
            self.text("music 資料夾裡還沒有音樂", x + 14, y + 42, 16, (190, 200, 215))
        by = y + 70
        self.mini_button(pygame.Rect(x + 10, by, 82, 34), "music_mini_prev", "上一首", lambda: self.music_step(-1), BTN_BLUE)
        if self.music_playing:
            self.mini_button(pygame.Rect(x + 97, by, 82, 34), "music_mini_stop", "停止", self.music_toggle, BTN_RED)
        else:
            self.mini_button(pygame.Rect(x + 97, by, 82, 34), "music_mini_play", "播放", self.music_toggle, BTN_GREEN)
        self.mini_button(pygame.Rect(x + 184, by, 82, 34), "music_mini_next", "下一首", lambda: self.music_step(1), BTN_BLUE)

    def click(self, pos):
        for b in reversed(self.buttons):
            if self.anims and not b.always:      # 牌還在飛的時候，只接受音樂控制這類按鈕
                continue
            if b.rect.collidepoint(pos):
                if b.color is not None:
                    self.play_sound("click")
                b.action()
                return

    def on_text(self, s):
        self.ime_text = ""
        if self.state == "bj_newname":
            self.input_text = (self.input_text + s)[:10]
        elif self.state == "bj_bet" and s.isdigit():
            self.set_bet(self.bet * 10 + int(s))

    def on_key(self, key):
        if self.ime_text:       # 輸入法還在組字時，Backspace、Enter 交給輸入法處理
            return
        if key == pygame.K_BACKSPACE:
            if self.state == "bj_newname":
                self.input_text = self.input_text[:-1]
            elif self.state == "bj_bet":
                self.set_bet(self.bet // 10)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.state == "bj_newname":
            self.confirm_new_player()

    def quit(self):
        pygame.quit()
        sys.exit()

    BACKGROUNDS = {"menu": "bg_menu", "bj_play": "bg_blackjack", "om_play": "bg_oldmaid"}

    def frame(self):
        self.buttons = []
        self.screen.fill(TABLE_GREEN)
        bg = self.ui(self.BACKGROUNDS.get(self.state, "bg_table"))
        if bg is not None:
            self.screen.blit(bg, (0, 0))
        self.run_timers()
        self.update_music()
        getattr(self, "draw_" + self.state)()
        self.draw_anims()
        if self.state in ("bj_play", "om_play") and self.audio_ok:
            self.draw_music_mini()          # 對局中左下角的小音樂控制，畫在最上層
        pygame.display.flip()

    async def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.quit()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.click(event.pos)
                elif event.type == pygame.TEXTINPUT:
                    self.on_text(event.text)
                elif event.type == pygame.TEXTEDITING:
                    self.ime_text = event.text if self.state == "bj_newname" else ""
                elif event.type == pygame.KEYDOWN:
                    self.on_key(event.key)
            self.frame()
            self.clock.tick(FPS)
            await asyncio.sleep(0)


async def main():
    await App().run()


asyncio.run(main())
