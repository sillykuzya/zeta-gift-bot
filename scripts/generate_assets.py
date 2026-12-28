"""
Генератор премиальных ассетов ZETA GIFT (экран выбора подарка с кубиками + 6 карточек NFT-подарков).

Запуск (нужен Pillow):
    pip install pillow
    python scripts/generate_assets.py

Результат: assets/welcome.png и assets/gift_1.png ... assets/gift_6.png.
Скрипт рисует всё векторно (градиенты, свечения, частицы), шрифты ищутся в системе,
при отсутствии — используется встроенный шрифт Pillow.
"""
import math
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

S = 2  # суперсэмплинг: рисуем в 2x и уменьшаем — края получаются гладкими


# ---------------------------------------------------------------- шрифты

def _find_font(names: list[str]) -> str | None:
    dirs = [
        "/root/bot/fonts",
        "/usr/share/fonts/truetype/dejavu",
        "/usr/share/fonts/truetype/roboto/unhinted",
        "/usr/share/fonts",
        "/system/fonts",
        os.path.expanduser("~/.fonts"),
    ]
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for f in files:
                if f in names:
                    return os.path.join(root, f)
    return None


FONT_BOLD = (
    _find_font(["gilroy-semibold.ttf", "Roboto-Bold.ttf", "DejaVuSans-Bold.ttf", "Inter-Medium.otf"])
)
FONT_MED = _find_font(["Roboto-Medium.ttf", "DejaVuSans.ttf", "Inter-Medium.otf"])
FONT_REG = _find_font(["Roboto-Regular.ttf", "DejaVuSans.ttf", "Inter-Medium.otf"])


def font(path: str | None, size: int) -> ImageFont.FreeTypeFont:
    if path and os.path.exists(path):
        return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


# ---------------------------------------------------------------- базовые помощники

def rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgba(c, a: int = 255) -> tuple[int, int, int, int]:
    if len(c) == 4:
        return c
    return (c[0], c[1], c[2], a)


def mix(c1, c2, t: float):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def vertical_gradient(size, top, bottom) -> Image.Image:
    w, h = size
    col = Image.new("RGBA", (1, h))
    px = []
    for y in range(h):
        t = y / max(1, h - 1)
        t = t * t * (3 - 2 * t)
        px.append(rgba(mix(top, bottom, t)))
    col.putdata(px)
    return col.resize((w, h), Image.Resampling.BILINEAR)


def diagonal_gradient(size, c1, c2) -> Image.Image:
    """Диагональный градиент слева-сверху вправо-вниз."""
    w, h = size
    small = Image.new("RGBA", (64, 64))
    data = []
    for y in range(64):
        for x in range(64):
            t = (x + y) / 126
            data.append(rgba(mix(c1, c2, t)))
    small.putdata(data)
    return small.resize((w, h), Image.Resampling.BICUBIC)


def add_glow(img: Image.Image, center, radius, color, alpha=170, blur=None) -> Image.Image:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = center
    d.ellipse((x - radius, y - radius, x + radius, y + radius), fill=rgba(color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur or radius * 0.45))
    return Image.alpha_composite(img, layer)


def add_ellipse_glow(img, bbox, color, alpha=170, blur=None) -> Image.Image:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse(bbox, fill=rgba(color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur or max(8, (bbox[2] - bbox[0]) * 0.18)))
    return Image.alpha_composite(img, layer)


def paste_glow_layer(img: Image.Image, layer: Image.Image, blur_radius: float, alpha: float = 1.0) -> Image.Image:
    """Добавляет мягкое свечение от альфа-канала слоя."""
    glow = layer.filter(ImageFilter.GaussianBlur(blur_radius))
    if alpha < 1.0:
        a = glow.getchannel("A").point(lambda v: int(v * alpha))
        glow.putalpha(a)
    return Image.alpha_composite(Image.alpha_composite(img, glow), layer)


def add_grid(img: Image.Image, step: int, color, alpha: int = 24, width: int = 2) -> Image.Image:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    w, h = img.size
    c = rgba(color, alpha)
    for x in range(0, w + 1, step):
        d.line((x, 0, x, h), fill=c, width=width)
    for y in range(0, h + 1, step):
        d.line((0, y, w, y), fill=c, width=width)
    return Image.alpha_composite(img, layer)


def add_particles(img: Image.Image, count: int, colors, seed: int, max_r: int = 5, alpha_range=(70, 190), avoid=None) -> Image.Image:
    rnd = random.Random(seed)
    w, h = img.size
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sharp = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dg = ImageDraw.Draw(glow)
    ds = ImageDraw.Draw(sharp)
    for _ in range(count):
        x = rnd.uniform(0, w)
        y = rnd.uniform(0, h)
        if avoid and any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in avoid):
            continue
        r = rnd.uniform(max_r * 0.25, max_r)
        c = rnd.choice(colors)
        a = rnd.randint(*alpha_range)
        dg.ellipse((x - r, y - r, x + r, y + r), fill=rgba(c, a))
        ds.ellipse((x - r * 0.55, y - r * 0.55, x + r * 0.55, y + r * 0.55), fill=rgba((255, 255, 255), min(255, a + 40)))
    glow = glow.filter(ImageFilter.GaussianBlur(max_r * 1.5))
    return Image.alpha_composite(Image.alpha_composite(img, glow), sharp)


def draw_sparkle(img: Image.Image, center, radius: float, color=(255, 255, 255), alpha: int = 230) -> Image.Image:
    """Четырёхлучевая звёздочка-блик."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = center
    r = radius
    k = radius * 0.18
    pts = [(x, y - r), (x + k, y - k), (x + r, y), (x + k, y + k),
           (x, y + r), (x - k, y + k), (x - r, y), (x - k, y - k)]
    d.polygon(pts, fill=rgba(color, alpha))
    d.ellipse((x - k * 1.6, y - k * 1.6, x + k * 1.6, y + k * 1.6), fill=(255, 255, 255, 255))
    return paste_glow_layer(img, layer, radius * 0.45, 0.85)


def gradient_polygon(img: Image.Image, pts, c1, c2, alpha: int = 255, outline=None, width: int = 0) -> Image.Image:
    """Заливает многоугольник вертикальным градиентом c1->c2 с необязательной обводкой."""
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    if alpha < 255:
        mask = mask.point(lambda v: v * alpha // 255)
    grad = vertical_gradient((w, h), c1, c2)
    img = Image.alpha_composite(img, Image.composite(grad, Image.new("RGBA", (w, h), (0, 0, 0, 0)), mask))
    if outline and width:
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.line(list(pts) + [pts[0]], fill=rgba(outline, 255), width=width, joint="curve")
        img = Image.alpha_composite(img, layer)
    return img


def gradient_rrect(img: Image.Image, box, radius: int, c1, c2, alpha: int = 255, outline=None, width: int = 0) -> Image.Image:
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=radius, fill=255)
    if alpha < 255:
        mask = mask.point(lambda v: v * alpha // 255)
    grad = vertical_gradient((w, h), c1, c2)
    img = Image.alpha_composite(img, Image.composite(grad, Image.new("RGBA", (w, h), (0, 0, 0, 0)), mask))
    if outline and width:
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle(box, radius=radius, outline=rgba(outline, 255), width=width)
        img = Image.alpha_composite(img, layer)
    return img


def draw_text_gradient(img: Image.Image, xy, text: str, fnt, c1, c2, anchor="mm", glow_color=None, glow_radius=24) -> Image.Image:
    """Текст с вертикальным градиентом и мягким свечением."""
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text(xy, text, font=fnt, fill=255, anchor=anchor)
    grad = vertical_gradient((w, h), c1, c2)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(grad, (0, 0), mask)
    if glow_color:
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        glow.paste(Image.new("RGBA", (w, h), rgba(glow_color)), (0, 0), mask)
        glow = glow.filter(ImageFilter.GaussianBlur(glow_radius))
        img = Image.alpha_composite(img, glow)
    return Image.alpha_composite(img, layer)


def draw_text_tracked(draw: ImageDraw.ImageDraw, xy, text: str, fnt, fill, tracking: float, anchor_center: bool = True):
    """Текст с увеличенным межбуквенным интервалом (для заголовков капсом)."""
    widths = [draw.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x, y = xy
    if anchor_center:
        x -= total / 2
    for ch, cw in zip(text, widths):
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += cw + tracking
    return total


def tracked_mask(width: int, height: int, xy, text: str, fnt, tracking: float) -> Image.Image:
    mask = Image.new("L", (width, height), 0)
    d = ImageDraw.Draw(mask)
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x, y = xy
    x -= total / 2
    for ch, cw in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=255)
        x += cw + tracking
    return mask


def paste_gradient_mask(img: Image.Image, mask: Image.Image, c1, c2, glow_color=None, glow_radius=20) -> Image.Image:
    w, h = img.size
    grad = vertical_gradient((w, h), c1, c2)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(grad, (0, 0), mask)
    if glow_color:
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        glow.paste(Image.new("RGBA", (w, h), rgba(glow_color)), (0, 0), mask)
        glow = glow.filter(ImageFilter.GaussianBlur(glow_radius))
        img = Image.alpha_composite(img, glow)
    return Image.alpha_composite(img, layer)


def star_points(cx, cy, r_out, r_in, n=5, rot=-math.pi / 2):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def diamond_points(cx, cy, rx, ry):
    return [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]


# ---------------------------------------------------------------- карточки подарков

GIFT_STYLES = {
    1: {
        "bg_top": rgb("#17110a"), "bg_bot": rgb("#2c1c08"),
        "c1": rgb("#ffe9a8"), "c2": rgb("#f5b53a"), "deep": rgb("#8a5410"),
        "glow": rgb("#ffb52e"), "glow2": rgb("#ff7a18"),
        "title": "GOLDEN TICKET", "num": "01",
    },
    2: {
        "bg_top": rgb("#0b0718"), "bg_bot": rgb("#1c0a36"),
        "c1": rgb("#e3a8ff"), "c2": rgb("#b64dff"), "deep": rgb("#4a1a8a"),
        "glow": rgb("#b14dff"), "glow2": rgb("#ff3db8"),
        "title": "NEON PASS", "num": "02",
    },
    3: {
        "bg_top": rgb("#06101c"), "bg_bot": rgb("#082338"),
        "c1": rgb("#b6f4ff"), "c2": rgb("#38c6ff"), "deep": rgb("#0e5f96"),
        "glow": rgb("#35c9ff"), "glow2": rgb("#3d7bff"),
        "title": "DIAMOND KEY", "num": "03",
    },
    4: {
        "bg_top": rgb("#160907"), "bg_bot": rgb("#2c100a"),
        "c1": rgb("#ffd08a"), "c2": rgb("#ff6a2a"), "deep": rgb("#8f2412"),
        "glow": rgb("#ff6a1f"), "glow2": rgb("#ff2d2d"),
        "title": "CYBER CHEST", "num": "04",
    },
    5: {
        "bg_top": rgb("#100718"), "bg_bot": rgb("#260b36"),
        "c1": rgb("#f0c2ff"), "c2": rgb("#a855f7"), "deep": rgb("#54188c"),
        "glow": rgb("#a855f7"), "glow2": rgb("#ff6ad5"),
        "title": "ROYAL CROWN", "num": "05",
    },
    6: {
        "bg_top": rgb("#070817"), "bg_bot": rgb("#120e2e"),
        "c1": rgb("#b8f6ff"), "c2": rgb("#8b6cff"), "deep": rgb("#3b2b9c"),
        "glow": rgb("#7c6cff"), "glow2": rgb("#22d3ee"),
        "title": "ZETA GENESIS", "num": "06",
    },
}


def card_base(number: int) -> Image.Image:
    st = GIFT_STYLES[number]
    W = 1024 * S
    img = vertical_gradient((W, W), st["bg_top"], st["bg_bot"])
    # цветные пятна-подсветки
    img = add_glow(img, (W * 0.5, W * 0.50), W * 0.38, st["glow"], 105, W * 0.20)
    img = add_glow(img, (W * 0.18, W * 0.16), W * 0.20, st["glow2"], 65, W * 0.13)
    img = add_glow(img, (W * 0.84, W * 0.84), W * 0.22, st["glow2"], 60, W * 0.14)
    img = add_grid(img, 64 * S, st["glow"], alpha=16, width=1 * S)
    # диагональный луч
    beam = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    bd.polygon([(W * 0.10, 0), (W * 0.28, 0), (W * 0.62, W), (W * 0.44, W)], fill=rgba(st["c1"], 16))
    beam = beam.filter(ImageFilter.GaussianBlur(18 * S))
    img = Image.alpha_composite(img, beam)
    # частицы
    img = add_particles(img, 85, [st["c1"], st["glow"], (255, 255, 255)], seed=number * 17 + 3, max_r=4 * S,
                        avoid=[(0, 0, W, 150 * S), (0, 910 * S, W, W)])
    # рамка
    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    m = 34 * S
    d.rounded_rectangle((m, m, W - m, W - m), radius=34 * S, outline=rgba(st["glow"], 115), width=2 * S)
    m2 = 52 * S
    d.rounded_rectangle((m2, m2, W - m2, W - m2), radius=24 * S, outline=rgba(st["c1"], 55), width=1 * S)
    # уголки
    L = 46 * S
    for cx, cy, dx, dy in [(m2, m2, 1, 1), (W - m2, m2, -1, 1), (m2, W - m2, 1, -1), (W - m2, W - m2, -1, -1)]:
        d.line([(cx, cy + dy * L), (cx, cy), (cx + dx * L, cy)], fill=rgba(st["c1"], 220), width=3 * S, joint="curve")
    img = Image.alpha_composite(img, layer)
    # подписи
    f_small = font(FONT_BOLD, 25 * S)
    f_num = font(FONT_BOLD, 26 * S)
    mask = tracked_mask(W, W, (W / 2, 74 * S), "ZETA GIFT", f_small, 9 * S)
    img = paste_gradient_mask(img, mask, st["c1"], (255, 255, 255))
    # линия с ромбиком под логотипом
    d2 = ImageDraw.Draw(img)
    ly = 120 * S
    d2.line([(W * 0.36, ly), (W * 0.47, ly)], fill=rgba(st["c1"], 150), width=2 * S)
    d2.line([(W * 0.53, ly), (W * 0.64, ly)], fill=rgba(st["c1"], 150), width=2 * S)
    d2.polygon(diamond_points(W * 0.5, ly, 7 * S, 7 * S), fill=rgba(st["c1"], 220))
    # номер
    f_caption = font(FONT_MED, 21 * S)
    mask_num = Image.new("L", (W, W), 0)
    dn = ImageDraw.Draw(mask_num)
    num_text = f"{st['num']} / 06"
    mask_num_tmp = tracked_mask(W, W, (W / 2 - 52 * S, 934 * S), num_text, f_num, 4 * S)
    ImageDraw.Draw(mask_num_tmp and Image.new("L", (W, W), 0))
    # нижняя строка: номер слева, подпись справа от него
    small_text = "NFT COLLECTION"
    w_num = sum(dn.textlength(ch, font=f_num) for ch in num_text) + 4 * S * (len(num_text) - 1)
    w_small = sum(dn.textlength(ch, font=f_caption) for ch in small_text) + 5 * S * (len(small_text) - 1)
    total = w_num + 22 * S + w_small
    x0 = (W - total) / 2
    mask_a = Image.new("L", (W, W), 0)
    da = ImageDraw.Draw(mask_a)
    x = x0
    for ch in num_text:
        da.text((x, 936 * S), ch, font=f_num, fill=255)
        x += da.textlength(ch, font=f_num) + 4 * S
    x += 22 * S
    mask_b = Image.new("L", (W, W), 0)
    db_ = ImageDraw.Draw(mask_b)
    for ch in small_text:
        db_.text((x, 941 * S), ch, font=f_caption, fill=255)
        x += db_.textlength(ch, font=f_caption) + 5 * S
    img = paste_gradient_mask(img, mask_a, st["c1"], (255, 255, 255), glow_color=st["glow"], glow_radius=12 * S)
    img = paste_gradient_mask(img, mask_b, rgb("#d7d2e6"), rgb("#9a93b3"))
    return img


# --- эмблемы (координаты в базовых 1024, умножаются на S) ---

def C(x, y):
    return (x * S, y * S)


def CP(pts):
    return [C(x, y) for x, y in pts]


def finish_layer(img: Image.Image, layer: Image.Image, glow_radius: float = 36, glow_alpha: float = 0.9) -> Image.Image:
    """Кладёт слой с его свечением на фон."""
    return paste_glow_layer(img, layer, glow_radius * S, glow_alpha)


def emblem_ticket(img: Image.Image, st) -> Image.Image:
    W = img.size[0]
    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    # основная форма билета на отдельном слое, чтобы повернуть
    tw, th = 560 * S, 330 * S
    t = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    gold2, deep = st["c2"], st["deep"]
    t = gradient_rrect(t, (0, 0, tw - 1, th - 1), 40 * S, rgb("#fff3c4"), gold2, outline=rgb("#fff7d6"), width=5 * S)
    # внутренняя рамка
    dt = ImageDraw.Draw(t)
    dt.rounded_rectangle((18 * S, 18 * S, tw - 19 * S, th - 19 * S), radius=28 * S,
                         outline=rgba(deep, 170), width=3 * S)
    # перфорация
    px = tw * 0.68
    for y in range(34 * S, th - 30 * S, 26 * S):
        dt.rounded_rectangle((px - 4 * S, y, px + 4 * S, y + 14 * S), radius=4 * S, fill=rgba(deep, 150))
    dt.ellipse((px - 22 * S, -22 * S, px + 22 * S, 22 * S), fill=(0, 0, 0, 0))
    # вырезы по краям перфорации (рисуем цветом фона-заглушки — потом перекроем прозрачностью)
    # основной номинал: звезда + Z
    f_z = font(FONT_BOLD, 150 * S)
    dt.text((tw * 0.35, th * 0.44), "Z", font=f_z, fill=rgba(rgb("#6b3d08"), 235), anchor="mm")
    dt.text((tw * 0.35 - 3 * S, th * 0.44 - 3 * S), "Z", font=f_z, fill=rgba(rgb("#fff0bd"), 220), anchor="mm")
    f_cap = font(FONT_BOLD, 21 * S)
    tracked = tracked_mask(tw, th, (tw * 0.35 + 2 * S, th * 0.72), "GOLDEN TICKET", f_cap, 5 * S)
    tl = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    tl.paste(Image.new("RGBA", (tw, th), rgba(deep, 220)), (0, 0), tracked)
    t = Image.alpha_composite(t, tl)
    dt = ImageDraw.Draw(t)
    # звёзды
    for sx, sy, r in [(tw * 0.35 - 130 * S, th * 0.30, 15 * S), (tw * 0.35 + 130 * S, th * 0.30, 15 * S),
                      (tw * 0.35 - 150 * S, th * 0.64, 10 * S), (tw * 0.35 + 150 * S, th * 0.64, 10 * S)]:
        dt.polygon(star_points(sx, sy, r, r * 0.42), fill=rgba(deep, 170))
    # правый корешок
    dt.polygon(star_points(tw * 0.84, th * 0.36, 34 * S, 15 * S), fill=rgba(rgb("#7a4708"), 230))
    dt.polygon(star_points(tw * 0.84, th * 0.36 - 2 * S, 28 * S, 12 * S), fill=rgba(rgb("#fff2c0"), 235))
    f_stub = font(FONT_BOLD, 30 * S)
    dt.text((tw * 0.84, th * 0.62), "VIP", font=f_stub, fill=rgba(rgb("#6b3d08"), 230), anchor="mm")
    dt.text((tw * 0.84, th * 0.76), "01", font=font(FONT_BOLD, 38 * S), fill=rgba(rgb("#6b3d08"), 230), anchor="mm")
    # блик
    shine = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shine)
    ds.polygon([(tw * 0.08, 0), (tw * 0.24, 0), (tw * 0.06, th), (-tw * 0.08, th)], fill=(255, 255, 255, 54))
    ds.polygon([(tw * 0.28, 0), (tw * 0.33, 0), (tw * 0.15, th), (tw * 0.10, th)], fill=(255, 255, 255, 30))
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw - 1, th - 1), radius=40 * S, fill=255)
    shine.putalpha(Image.composite(shine.getchannel("A"), Image.new("L", (tw, th), 0), mask))
    t = Image.alpha_composite(t, shine)
    rot = t.rotate(11, resample=Image.Resampling.BICUBIC, expand=True)
    rx = int(W * 0.5 - rot.size[0] / 2)
    ry = int(W * 0.5 - rot.size[1] / 2 - 12 * S)
    layer.alpha_composite(rot, (rx, ry))
    img = finish_layer(img, layer, 34, 0.95)
    img = add_ellipse_glow(img, (W * 0.5 - 260 * S, W * 0.5 + 210 * S, W * 0.5 + 260 * S, W * 0.5 + 255 * S),
                           rgb("#000000"), 120, 22 * S)
    return img


def emblem_pass(img: Image.Image, st) -> Image.Image:
    W = img.size[0]
    cw, ch = 500 * S, 350 * S
    t = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    # фон карты: диагональный градиент
    grad = diagonal_gradient((cw, ch), rgb("#7b2cff"), rgb("#24084d"))
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=40 * S, fill=255)
    t = Image.alpha_composite(t, Image.composite(grad, Image.new("RGBA", (cw, ch), (0, 0, 0, 0)), mask))
    # розовое свечение сверху справа
    t = add_ellipse_glow(t, (cw * 0.55, -ch * 0.25, cw * 1.15, ch * 0.55), rgb("#ff3db8"), 150, 40 * S)
    t = add_ellipse_glow(t, (-cw * 0.15, ch * 0.55, cw * 0.45, ch * 1.2), rgb("#39d5ff"), 80, 36 * S)
    # маска снова, чтобы свечение не вылезло за скругление
    t.putalpha(Image.composite(t.getchannel("A"), Image.new("L", (cw, ch), 0), mask))
    d = ImageDraw.Draw(t)
    d.rounded_rectangle((3 * S, 3 * S, cw - 4 * S, ch - 4 * S), radius=39 * S, outline=rgb("#ff7ae0"), width=5 * S)
    d.rounded_rectangle((18 * S, 18 * S, cw - 19 * S, ch - 19 * S), radius=30 * S, outline=rgba(rgb("#ffffff"), 70), width=2 * S)
    # чип
    chip = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    chip = gradient_rrect(chip, (52 * S, 100 * S, 148 * S, 184 * S), 16 * S, rgb("#fff0b8"), rgb("#d49a36"), outline=rgb("#fff8dd"), width=2 * S)
    dc = ImageDraw.Draw(chip)
    for yy in (126, 148, 170):
        dc.line([(60 * S, yy * S), (140 * S, yy * S)], fill=rgba(rgb("#7a4a10"), 150), width=2 * S)
    dc.line([(104 * S, 108 * S), (104 * S, 178 * S)], fill=rgba(rgb("#7a4a10"), 150), width=2 * S)
    dc.rounded_rectangle((90 * S, 126 * S, 118 * S, 160 * S), radius=6 * S, outline=rgba(rgb("#7a4a10"), 170), width=2 * S)
    t = Image.alpha_composite(t, chip)
    # бесконтактные волны
    d = ImageDraw.Draw(t)
    for i, r in enumerate((22, 36, 50)):
        d.arc((cw - 100 * S - r * S, 74 * S - r * S, cw - 100 * S + r * S, 74 * S + r * S),
              start=-55, end=55, fill=rgba(rgb("#ffffff"), 170 - i * 25), width=4 * S)
    # заголовок
    f_big = font(FONT_BOLD, 56 * S)
    d.text((52 * S, 222 * S), "NEON", font=f_big, fill=rgb("#ffffff"))
    d.text((52 * S, 278 * S), "PASS", font=f_big, fill=rgb("#ffb3f0"))
    # номер карты
    d.text((52 * S, 348 * S), "••••  ••••  ••••  0002", font=font(FONT_MED, 22 * S), fill=rgba(rgb("#ffffff"), 190))
    # голограмма-ромб
    hc = (cw - 92 * S, ch - 90 * S)
    hol = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    dh = ImageDraw.Draw(hol)
    for i, (r, col) in enumerate([(48, rgb("#39d5ff")), (38, rgb("#a855f7")), (28, rgb("#ff3db8")), (17, rgb("#ffe27a"))]):
        dh.polygon(diamond_points(hc[0], hc[1], r * S, r * S), fill=rgba(col, 220))
    t = Image.alpha_composite(t, hol.filter(ImageFilter.GaussianBlur(1 * S)))
    # снова аккуратно обрезаем по маске и возвращаем рамку
    t.putalpha(Image.composite(t.getchannel("A"), Image.new("L", (cw, ch), 0), mask))
    d = ImageDraw.Draw(t)
    d.rounded_rectangle((3 * S, 3 * S, cw - 4 * S, ch - 4 * S), radius=39 * S, outline=rgb("#ff7ae0"), width=5 * S)
    # блик-диагональ
    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    ds.polygon([(cw * 0.45, 0), (cw * 0.63, 0), (cw * 0.33, ch), (cw * 0.15, ch)], fill=(255, 255, 255, 34))
    ds.polygon([(cw * 0.70, 0), (cw * 0.74, 0), (cw * 0.44, ch), (cw * 0.40, ch)], fill=(255, 255, 255, 22))
    sh.putalpha(Image.composite(sh.getchannel("A"), Image.new("L", (cw, ch), 0), mask))
    t = Image.alpha_composite(t, sh)
    rot = t.rotate(-9, resample=Image.Resampling.BICUBIC, expand=True)
    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    layer.alpha_composite(rot, (int(W / 2 - rot.size[0] / 2), int(W / 2 - rot.size[1] / 2)))
    img = finish_layer(img, layer, 40, 0.95)
    return img


def emblem_key(img: Image.Image, st) -> Image.Image:
    W = img.size[0]
    edge = rgb("#eafcff")
    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    # рисуем ключ вертикально на слое, потом повернём
    k = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    cx, cy = 512 * S, 470 * S
    # древко
    k = gradient_rrect(k, (cx - 21 * S, cy + 100 * S, cx + 21 * S, cy + 330 * S), 8 * S,
                       rgb("#eafcff"), rgb("#4bb8e8"), outline=edge, width=3 * S)
    # зубцы
    k = gradient_rrect(k, (cx + 10 * S, cy + 210 * S, cx + 86 * S, cy + 248 * S), 8 * S,
                       rgb("#f4feff"), rgb("#5cc9f2"), outline=edge, width=3 * S)
    k = gradient_rrect(k, (cx + 10 * S, cy + 272 * S, cx + 118 * S, cy + 310 * S), 8 * S,
                       rgb("#f4feff"), rgb("#5cc9f2"), outline=edge, width=3 * S)
    # бородка снизу
    k = gradient_rrect(k, (cx - 21 * S, cy + 322 * S, cx + 21 * S, cy + 352 * S), 8 * S,
                       rgb("#f4feff"), rgb("#3f9cd0"), outline=edge, width=3 * S)
    # грани бриллианта (ромб)
    top, right, bottom, left = (cx, cy - 150 * S), (cx + 150 * S, cy - 10 * S), (cx, cy + 130 * S), (cx - 150 * S, cy - 10 * S)
    mid = (cx, cy - 6 * S)
    # внешний ромб
    k = gradient_polygon(k, [top, right, bottom, left], rgb("#e9fdff"), rgb("#3aa6dc"), outline=edge, width=4 * S)
    # грани (разные оттенки)
    facets = [
        ([top, left, mid], rgb("#ffffff"), rgb("#bff1ff")),
        ([top, mid, right], rgb("#d9fbff"), rgb("#6fd2f5")),
        ([left, bottom, mid], rgb("#8fe2fa"), rgb("#2b86c4")),
        ([mid, bottom, right], rgb("#7cd8f6"), rgb("#1c6aae")),
        ([top, right, mid], rgb("#ffffff"), rgb("#9fe8ff")),
    ]
    for pts, c1, c2 in facets:
        k = gradient_polygon(k, pts, c1, c2, alpha=150)
    dk = ImageDraw.Draw(k)
    # линии огранки
    for a, b in [(top, mid), (left, mid), (right, mid), (bottom, mid), (top, left), (top, right), (bottom, left), (bottom, right)]:
        dk.line([a, b], fill=rgba(edge, 220), width=2 * S)
    # внутренний ромб
    inner = diamond_points(cx, cy - 12 * S, 66 * S, 58 * S)
    k = gradient_polygon(k, inner, rgb("#ffffff"), rgb("#5fcdf4"), alpha=135, outline=rgba(edge, 190), width=2 * S)
    # сияние в центре
    k = add_glow(k, (cx, cy - 12 * S), 46 * S, rgb("#c9f7ff"), 200, 26 * S)
    dk = ImageDraw.Draw(k)
    dk.polygon(star_points(cx, cy - 12 * S, 34 * S, 13 * S, 4), fill=rgba(rgb("#ffffff"), 245))
    # блики на древке
    dk.line([(cx - 10 * S, cy + 118 * S), (cx - 10 * S, cy + 310 * S)], fill=rgba(rgb("#ffffff"), 150), width=3 * S)
    rot = k.rotate(36, resample=Image.Resampling.BICUBIC, center=(W / 2, W / 2))
    layer = Image.alpha_composite(layer, rot)
    img = finish_layer(img, layer, 38, 0.95)
    img = draw_sparkle(img, (W * 0.74, W * 0.29), 34 * S, rgb("#c9f7ff"))
    img = draw_sparkle(img, (W * 0.25, W * 0.68), 22 * S, rgb("#ffffff"))
    return img


def emblem_chest(img: Image.Image, st) -> Image.Image:
    W = img.size[0]
    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    # тень-подставка
    layer = add_ellipse_glow(layer, (300 * S, 660 * S, 724 * S, 730 * S), rgb("#000000"), 140, 16 * S)
    # корпус
    layer = gradient_rrect(layer, (304 * S, 410 * S, 720 * S, 672 * S), 26 * S,
                           rgb("#4a1a12"), rgb("#1d0908"), outline=rgb("#ff8a3c"), width=5 * S)
    # крышка (чуть шире)
    layer = gradient_rrect(layer, (286 * S, 318 * S, 738 * S, 420 * S), 30 * S,
                           rgb("#ff8f45"), rgb("#7a2210"), outline=rgb("#ffc27a"), width=5 * S)
    d = ImageDraw.Draw(layer)
    # блик на крышке
    d.rounded_rectangle((312 * S, 334 * S, 712 * S, 356 * S), radius=10 * S, fill=rgba(rgb("#ffe1b0"), 90))
    # золотые вертикальные полосы
    for x1, x2 in ((318, 354), (670, 706)):
        layer = gradient_rrect(layer, (x1 * S, 322 * S, x2 * S, 668 * S), 8 * S,
                               rgb("#ffd489"), rgb("#b35c1a"), outline=rgb("#ffe8b8"), width=2 * S)
    # светящаяся щель между крышкой и корпусом
    seam = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ds = ImageDraw.Draw(seam)
    ds.rounded_rectangle((298 * S, 412 * S, 726 * S, 434 * S), radius=8 * S, fill=rgb("#ffb347"))
    ds.rounded_rectangle((306 * S, 418 * S, 718 * S, 428 * S), radius=4 * S, fill=rgb("#fff1c9"))
    img_glow = seam.filter(ImageFilter.GaussianBlur(16 * S))
    layer = Image.alpha_composite(layer, Image.composite(img_glow, Image.new("RGBA", (W, W), (0, 0, 0, 0)), seam.getchannel("A")))
    # вертикальная энергетическая линия под замком
    d = ImageDraw.Draw(layer)
    # замок
    layer = gradient_rrect(layer, (466 * S, 448 * S, 558 * S, 566 * S), 20 * S,
                           rgb("#ffe19a"), rgb("#c2701e"), outline=rgb("#fff3d0"), width=4 * S)
    d = ImageDraw.Draw(layer)
    d.ellipse((492 * S, 478 * S, 532 * S, 518 * S), fill=rgb("#2a0d08"))
    d.polygon([(500 * S, 510 * S), (524 * S, 510 * S), (532 * S, 548 * S), (492 * S, 548 * S)], fill=rgb("#2a0d08"))
    d.arc((486 * S, 464 * S, 538 * S, 520 * S), start=180, end=360, fill=rgba(rgb("#fff3d0"), 170), width=3 * S)
    # угловые заклёпки
    for gx, gy in [(332, 450), (332, 632), (692, 450), (692, 632)]:
        d.ellipse((gx * S - 9 * S, gy * S - 9 * S, gx * S + 9 * S, gy * S + 9 * S), fill=rgb("#ffe3a6"))
    # нижняя окантовка
    layer = gradient_rrect(layer, (300 * S, 646 * S, 724 * S, 682 * S), 14 * S,
                           rgb("#ffc574"), rgb("#a85016"), outline=rgb("#ffe7bd"), width=2 * S)
    layer = Image.alpha_composite(layer, img_glow)
    img = finish_layer(img, layer, 34, 0.9)
    # искры-угольки
    for sx, sy, r, col in [(258, 360, 16, rgb("#ffb347")), (776, 430, 12, rgb("#ff7a2a")),
                           (742, 290, 20, rgb("#ffd28a")), (276, 540, 11, rgb("#ff9d3c"))]:
        img = draw_sparkle(img, (sx * S, sy * S), r * S, col)
    return img


def emblem_crown(img: Image.Image, st) -> Image.Image:
    W = img.size[0]
    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    gold_l, gold_m, gold_d = rgb("#fff0b8"), rgb("#f6b93f"), rgb("#a8651c")
    # корона
    crown_pts = [(308 * S, 612 * S), (268 * S, 356 * S), (400 * S, 470 * S), (512 * S, 300 * S),
                 (624 * S, 470 * S), (756 * S, 356 * S), (716 * S, 612 * S)]
    # мягкая заливка + объём
    layer = gradient_polygon(layer, crown_pts, gold_l, gold_m, outline=rgb("#fff7d9"), width=6 * S)
    # затемнение правой половины для объёма
    layer = gradient_polygon(layer, [(512 * S, 300 * S), (624 * S, 470 * S), (756 * S, 356 * S),
                                     (716 * S, 612 * S), (512 * S, 612 * S)], gold_m, gold_d, alpha=90)
    d = ImageDraw.Draw(layer)
    # внутренние грани
    d.line([(268 * S, 356 * S), (350 * S, 612 * S)], fill=rgba(rgb("#fff6d0"), 180), width=4 * S)
    d.line([(756 * S, 356 * S), (674 * S, 612 * S)], fill=rgba(rgb("#8a4c12"), 170), width=4 * S)
    d.line([(512 * S, 300 * S), (512 * S, 612 * S)], fill=rgba(rgb("#fff6d0"), 130), width=3 * S)
    # обод
    layer = gradient_rrect(layer, (300 * S, 596 * S, 724 * S, 690 * S), 26 * S,
                           rgb("#ffe9a8"), rgb("#c98028"), outline=rgb("#fff3cf"), width=4 * S)
    d = ImageDraw.Draw(layer)
    d.line([(322 * S, 612 * S), (702 * S, 612 * S)], fill=rgba(rgb("#fff8e0"), 170), width=3 * S)
    d.line([(322 * S, 676 * S), (702 * S, 676 * S)], fill=rgba(rgb("#7a4310"), 140), width=3 * S)
    # камни на пиках
    for gx, gy, r in [(268, 348, 28), (512, 292, 34), (756, 348, 28), (400, 462, 18), (624, 462, 18)]:
        layer = add_glow(layer, (gx * S, gy * S), r * 2.0 * S, st["glow"], 130, 14 * S)
    d = ImageDraw.Draw(layer)
    for gx, gy, r in [(268, 348, 22), (512, 292, 27), (756, 348, 22), (400, 462, 13), (624, 462, 13)]:
        d.polygon(diamond_points(gx * S, gy * S, r * S, r * 1.15 * S), fill=rgb("#e9b8ff"), outline=rgb("#ffffff"))
        d.polygon(diamond_points(gx * S - r * 0.25 * S, gy * S - r * 0.25 * S, r * 0.45 * S, r * 0.5 * S), fill=rgba(rgb("#ffffff"), 200))
    # камни на ободе
    for gx, gy, r, col in [(360, 644, 15, rgb("#c084fc")), (512, 644, 21, rgb("#ff7ae0")), (664, 644, 15, rgb("#c084fc")),
                           (436, 644, 9, rgb("#f5d0fe")), (588, 644, 9, rgb("#f5d0fe"))]:
        d.ellipse((gx * S - r * S, gy * S - r * S, gx * S + r * S, gy * S + r * S), fill=col, outline=rgb("#fff6ff"), width=2 * S)
        d.ellipse((gx * S - r * 0.45 * S, gy * S - r * 0.55 * S, gx * S - r * 0.05 * S, gy * S - r * 0.15 * S),
                  fill=rgba(rgb("#ffffff"), 220))
    img = finish_layer(img, layer, 38, 0.95)
    img = draw_sparkle(img, (W * 0.78, W * 0.26), 28 * S, rgb("#fff0c0"))
    img = draw_sparkle(img, (W * 0.22, W * 0.62), 20 * S, rgb("#f3d4ff"))
    return img


def emblem_crystal(img: Image.Image, st) -> Image.Image:
    W = img.size[0]
    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    # орбиты (задняя половина)
    def orbit(cx, cy, rx, ry, angle, col, alpha=170, width=4):
        size = int(max(rx, ry) * 2.6 * S)
        l = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        dl = ImageDraw.Draw(l)
        dl.ellipse((size / 2 - rx * S, size / 2 - ry * S, size / 2 + rx * S, size / 2 + ry * S),
                   outline=rgba(col, alpha), width=width * S)
        l = l.filter(ImageFilter.GaussianBlur(0.6 * S))
        l = l.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False)
        return l, (int(cx * S - size / 2), int(cy * S - size / 2))

    for (cx, cy, rx, ry, ang, col, al) in [(512, 500, 360, 120, -22, rgb("#39d5ff"), 110),
                                           (512, 500, 330, 100, 38, rgb("#c084fc"), 100)]:
        l, pos = orbit(cx, cy, rx, ry, ang, col, al, 3)
        layer.alpha_composite(l, pos)

    # кристалл: грани
    A, B, Cc, D, E, F = (512, 236), (686, 390), (638, 608), (512, 782), (386, 608), (338, 390)
    O = (512, 474)  # внутренняя точка схождения граней
    P = lambda p: C(*p)
    facets = [
        ([A, F, O], rgb("#b9fbff"), rgb("#38bdf8"), 235),
        ([A, B, O], rgb("#ffd1fb"), rgb("#c084fc"), 235),
        ([F, E, O], rgb("#c4b5fd"), rgb("#6d28d9"), 235),
        ([B, Cc, O], rgb("#a5f3fc"), rgb("#3b82f6"), 235),
        ([E, D, O], rgb("#7dd3fc"), rgb("#4338ca"), 235),
        ([Cc, D, O], rgb("#f0abfc"), rgb("#7c3aed"), 235),
    ]
    for pts, c1, c2, a in facets:
        layer = gradient_polygon(layer, [P(p) for p in pts], c1, c2, alpha=a)
    # яркая центральная грань
    layer = gradient_polygon(layer, [P(A), P(B), P(Cc), P(D), P(E), P(F)], (0, 0, 0), (0, 0, 0), alpha=0)
    # верхняя площадка
    layer = gradient_polygon(layer, CP([(A[0] - 60, A[1] + 96), A, (A[0] + 60, A[1] + 96), (512, 420)]),
                             rgb("#ffffff"), rgb("#bdefff"), alpha=120)
    # рёбра
    d = ImageDraw.Draw(layer)
    for p in (A, B, Cc, D, E, F):
        d.line([P(O), P(p)], fill=rgba(rgb("#ffffff"), 170), width=2 * S)
    d.line([P(A), P(B), P(Cc), P(D), P(E), P(F), P(A)], fill=rgb("#f5feff"), width=5 * S, joint="curve")
    # внутреннее сияние
    layer = add_glow(layer, (512 * S, 500 * S), 110 * S, rgb("#ffffff"), 130, 46 * S)
    layer = add_glow(layer, (512 * S, 474 * S), 60 * S, rgb("#a5f3fc"), 160, 30 * S)
    # звёздочка в центре
    d = ImageDraw.Draw(layer)
    d.polygon(star_points(512 * S, 470 * S, 58 * S, 16 * S, 4), fill=rgba(rgb("#ffffff"), 235))
    d.polygon(star_points(512 * S, 470 * S, 30 * S, 9 * S, 4), fill=rgba(rgb("#e0fbff"), 255))
    # передние дуги орбит
    for (cx, cy, rx, ry, ang, col, al, start) in [(512, 500, 360, 120, -22, rgb("#7de8ff"), 190, 10),
                                                  (512, 500, 330, 100, 38, rgb("#e9b8ff"), 180, 190)]:
        size = int(max(rx, ry) * 2.6 * S)
        arc = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        da = ImageDraw.Draw(arc)
        da.arc((size / 2 - rx * S, size / 2 - ry * S, size / 2 + rx * S, size / 2 + ry * S),
               start=start, end=start + 110, fill=rgba(col, al), width=4 * S)
        arc = arc.rotate(ang, resample=Image.Resampling.BICUBIC, expand=False)
        layer.alpha_composite(arc, (int(cx * S - size / 2), int(cy * S - size / 2)))
    img = finish_layer(img, layer, 44, 1.0)
    # звёзды
    img = draw_sparkle(img, (W * 0.20, W * 0.24), 30 * S, rgb("#a5f3fc"))
    img = draw_sparkle(img, (W * 0.80, W * 0.32), 24 * S, rgb("#f0abfc"))
    img = draw_sparkle(img, (W * 0.74, W * 0.76), 18 * S, rgb("#ffffff"))
    img = draw_sparkle(img, (W * 0.26, W * 0.72), 16 * S, rgb("#c4b5fd"))
    return img


EMBLEMS = {1: emblem_ticket, 2: emblem_pass, 3: emblem_key, 4: emblem_chest, 5: emblem_crown, 6: emblem_crystal}


def make_gift(number: int, out: Path):
    st = GIFT_STYLES[number]
    img = card_base(number)
    W = img.size[0]
    # лёгкое затемнение под эмблемой для контраста
    img = add_glow(img, (W * 0.5, W * 0.5), W * 0.30, rgb("#000000"), 110, W * 0.22)
    img = EMBLEMS[number](img, st)
    # виньетка
    img = add_ellipse_glow(img, (-W * 0.25, -W * 0.25, W * 0.45, W * 0.45), rgb("#000000"), 80, W * 0.25)
    img = add_ellipse_glow(img, (W * 0.55, W * 0.55, W * 1.25, W * 1.25), rgb("#000000"), 80, W * 0.25)
    img = img.resize((1024, 1024), Image.Resampling.LANCZOS).convert("RGB")
    img.save(out, "PNG", optimize=True)
    print("saved", out, out.stat().st_size // 1024, "KB")


# ---------------------------------------------------------------- баннер

def make_welcome(out: Path):
    BW, BH = 1280, 720
    W, H = BW * S, BH * S
    img = vertical_gradient((W, H), rgb("#07060f"), rgb("#100a22"))
    # фоновые свечения
    img = add_glow(img, (W * 0.74, H * 0.46), W * 0.34, rgb("#7c3aed"), 125, W * 0.15)
    img = add_glow(img, (W * 0.86, H * 0.52), W * 0.20, rgb("#f59e0b"), 75, W * 0.10)
    img = add_glow(img, (W * 0.12, H * 0.95), W * 0.22, rgb("#4c1d95"), 85, W * 0.12)
    img = add_glow(img, (W * 0.95, H * 0.08), W * 0.16, rgb("#ff3db8"), 45, W * 0.10)
    img = add_grid(img, 64 * S, rgb("#8b5cf6"), alpha=15, width=1 * S)
    img = add_particles(img, 130, [rgb("#ffe9a8"), rgb("#c4b5fd"), rgb("#7dd3fc"), (255, 255, 255)], seed=42, max_r=4 * S)
    # рамка
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    m = 26 * S
    d.rounded_rectangle((m, m, W - m, H - m), radius=26 * S, outline=rgba(rgb("#f5c35a"), 85), width=2 * S)
    m2 = 40 * S
    d.rounded_rectangle((m2, m2, W - m2, H - m2), radius=18 * S, outline=rgba(rgb("#c4b5fd"), 45), width=1 * S)
    L = 48 * S
    for cx, cy, dx, dy in [(m2, m2, 1, 1), (W - m2, m2, -1, 1), (m2, H - m2, 1, -1), (W - m2, H - m2, -1, -1)]:
        d.line([(cx, cy + dy * L), (cx, cy), (cx + dx * L, cy)], fill=rgba(rgb("#ffe9a8"), 220), width=3 * S, joint="curve")
    img = Image.alpha_composite(img, layer)

    # ---------- левая часть: текст
    f_badge = font(FONT_MED, 19 * S)
    badge_text = "ПРЕМИУМ-РОЗЫГРЫШ NFT"
    # плашка
    pill = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dp = ImageDraw.Draw(pill)
    dp.rounded_rectangle((88 * S, 82 * S, 480 * S, 132 * S), radius=25 * S, fill=rgba(rgb("#f5c35a"), 24),
                         outline=rgba(rgb("#f5c35a"), 180), width=2 * S)
    img = Image.alpha_composite(img, pill)
    img = paste_gradient_mask(img, tracked_mask(W, H, (284 * S, 96 * S), badge_text, f_badge, 3.5 * S),
                              rgb("#ffe9a8"), rgb("#f5b53a"))

    # Заголовок ZETA GIFT
    f_title = font(FONT_BOLD, 126 * S)
    title_mask = tracked_mask(W, H, (88 * S + 430 * S, 168 * S), "ZETA GIFT", f_title, 2 * S)
    # тень
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (W, H), (0, 0, 0, 180)), (0, 0), title_mask)
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(10 * S)))
    img = paste_gradient_mask(img, title_mask, rgb("#ffffff"), rgb("#f6c453"), glow_color=rgb("#f59e0b"), glow_radius=26 * S)

    # подзаголовок
    d = ImageDraw.Draw(img)
    f_sub = font(FONT_BOLD, 36 * S)
    tracked_mask_sub = tracked_mask(W, H, (90 * S + 310 * S, 330 * S), "NFT-ПОДАРКИ", f_sub, 9 * S)
    img = paste_gradient_mask(img, tracked_mask_sub, rgb("#ffe9a8"), rgb("#f5b53a"))
    # линия
    d = ImageDraw.Draw(img)
    d.line([(90 * S, 396 * S), (640 * S, 396 * S)], fill=rgba(rgb("#f5c35a"), 150), width=2 * S)
    d.line([(90 * S, 396 * S), (230 * S, 396 * S)], fill=rgb("#ffe9a8"), width=4 * S)

    # описание с золотой полосой
    d.rounded_rectangle((90 * S, 432 * S, 97 * S, 560 * S), radius=4 * S, fill=rgb("#f5c35a"))
    f_desc = font(FONT_MED, 31 * S)
    d.text((124 * S, 432 * S), "Один бросок кубика —", font=f_desc, fill=rgb("#f4f1ff"))
    d.text((124 * S, 478 * S), "и ты узнаёшь свой NFT-подарок.", font=f_desc, fill=rgb("#f4f1ff"))
    f_desc2 = font(FONT_REG, 26 * S)
    d.text((124 * S, 530 * S), "Три простых шага · без вложений", font=f_desc2, fill=rgba(rgb("#c9c3e6"), 235))

    # фишки
    f_chip_b = font(FONT_BOLD, 22 * S)
    f_chip_s = font(FONT_MED, 16 * S)
    chips = [("6", "NFT-КАРТОЧЕК"), ("3", "ПРОСТЫХ ШАГА"), ("0", "ВЛОЖЕНИЙ")]
    x = 90 * S
    for big, small in chips:
        # ширина зависит от текста
        tmp = ImageDraw.Draw(img)
        w_small = sum(tmp.textlength(ch, font=f_chip_s) for ch in small) + 2 * S * len(small)
        w_big = tmp.textlength(big, font=f_chip_b)
        cw = int(max(128 * S, w_big + w_small + 52 * S))
        chip = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dch = ImageDraw.Draw(chip)
        dch.rounded_rectangle((x, 600 * S, x + cw, 654 * S), radius=16 * S, fill=rgba(rgb("#0f0b1f"), 170),
                              outline=rgba(rgb("#f5c35a"), 120), width=2 * S)
        img = Image.alpha_composite(img, chip)
        d = ImageDraw.Draw(img)
        d.text((x + 20 * S, 627 * S), big, font=f_chip_b, fill=rgb("#ffd47a"), anchor="lm")
        tx = x + 20 * S + w_big + 12 * S
        ty = 627 * S - 11 * S
        for ch in small:
            d.text((tx, ty), ch, font=f_chip_s, fill=rgb("#ece8ff"))
            tx += d.textlength(ch, font=f_chip_s) + 2 * S
        x += cw + 16 * S

    # ---------- правая часть: подарок с кристаллом
    # орбита вокруг подарка
    orb = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    do = ImageDraw.Draw(orb)
    cx, cy = 972 * S, 426 * S
    do.ellipse((cx - 300 * S, cy - 84 * S, cx + 300 * S, cy + 84 * S), outline=rgba(rgb("#c4b5fd"), 130), width=3 * S)
    orb = orb.rotate(-18, resample=Image.Resampling.BICUBIC, center=(cx, cy))
    img = Image.alpha_composite(img, orb.filter(ImageFilter.GaussianBlur(0.5 * S)))
    img = draw_sparkle(img, (cx + 286 * S, cy - 120 * S), 26 * S, rgb("#ffe9a8"))
    img = draw_sparkle(img, (cx - 280 * S, cy + 110 * S), 18 * S, rgb("#c4b5fd"))

    gift = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dg = ImageDraw.Draw(gift)
    # тень-основание
    gift = add_ellipse_glow(gift, (cx - 170 * S, cy + 214 * S, cx + 170 * S, cy + 262 * S), rgb("#000000"), 150, 22 * S)
    # корпус подарка
    gift = gradient_rrect(gift, (cx - 138 * S, cy - 28 * S, cx + 138 * S, cy + 204 * S), 26 * S,
                          rgb("#43208f"), rgb("#190b3d"), outline=rgb("#a78bfa"), width=4 * S)
    # внутреннее свечение корпуса
    gift = add_ellipse_glow(gift, (cx - 120 * S, cy + 10 * S, cx + 120 * S, cy + 190 * S), rgb("#8b5cf6"), 85, 34 * S)
    # крышка
    gift = gradient_rrect(gift, (cx - 160 * S, cy - 84 * S, cx + 160 * S, cy - 20 * S), 24 * S,
                          rgb("#8b5cf6"), rgb("#3b1d8a"), outline=rgb("#e9d5ff"), width=4 * S)
    # блик на крышке
    dg = ImageDraw.Draw(gift)
    dg.rounded_rectangle((cx - 134 * S, cy - 70 * S, cx + 60 * S, cy - 54 * S), radius=8 * S, fill=rgba(rgb("#ffffff"), 85))
    # ленты: вертикальная и на крышке
    gift = gradient_rrect(gift, (cx - 24 * S, cy - 88 * S, cx + 24 * S, cy + 208 * S), 8 * S,
                          rgb("#ffe9a8"), rgb("#e09a2b"), outline=rgb("#fff6d8"), width=2 * S)
    # бант: две петли с «дырками» + узел
    bow_l = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lw, lh = int(186 * S), int(104 * S)
    for side in (-1, 1):
        loop = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
        dl = ImageDraw.Draw(loop)
        dl.ellipse((0, 0, lw - 1, lh - 1), fill=rgb("#f6c453"), outline=rgb("#fff3cf"), width=3 * S)
        # внутренний блик и тёмная середина петли
        dl.ellipse((int(lw * 0.10), int(lh * 0.12), int(lw * 0.62), int(lh * 0.42)), fill=rgba(rgb("#fff0b8"), 120))
        dl.ellipse((int(lw * 0.27), int(lh * 0.27), int(lw * 0.73), int(lh * 0.73)), fill=rgb("#2b1858"),
                   outline=rgba(rgb("#fff3cf"), 130), width=2 * S)
        loop = loop.rotate(side * 24, resample=Image.Resampling.BICUBIC, expand=True)
        px = int(cx - loop.size[0] / 2 + side * 66 * S)
        py = int(cy - 124 * S - loop.size[1] / 2)
        bow_l.alpha_composite(loop, (px, py))
    gift = Image.alpha_composite(gift, bow_l)
    dg = ImageDraw.Draw(gift)
    # узел банта
    dg.ellipse((cx - 32 * S, cy - 146 * S, cx + 32 * S, cy - 94 * S), fill=rgb("#ffe09a"), outline=rgb("#fff8e0"), width=3 * S)
    dg.ellipse((cx - 16 * S, cy - 137 * S, cx + 4 * S, cy - 119 * S), fill=rgba(rgb("#ffffff"), 170))
    # медальон с Z на корпусе
    dg.ellipse((cx - 54 * S, cy + 34 * S, cx + 54 * S, cy + 142 * S), fill=rgb("#0e0824"), outline=rgb("#f6c453"), width=5 * S)
    dg.ellipse((cx - 44 * S, cy + 44 * S, cx + 44 * S, cy + 132 * S), outline=rgba(rgb("#ffe9a8"), 110), width=2 * S)
    f_z = font(FONT_BOLD, 62 * S)
    dg.text((cx + 2 * S, cy + 86 * S), "Z", font=f_z, fill=rgb("#ffd47a"), anchor="mm")
    # нижняя окантовка
    gift = gradient_rrect(gift, (cx - 144 * S, cy + 188 * S, cx + 144 * S, cy + 212 * S), 10 * S,
                          rgb("#f6c453"), rgb("#a8651c"), outline=rgb("#fff3cf"), width=2 * S)

    # кристалл над подарком
    gem = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gx, gy = cx, cy - 206 * S
    A, B, Cc, D, E, F = (gx, gy - 76 * S), (gx + 58 * S, gy - 10 * S), (gx + 42 * S, gy + 42 * S), (gx, gy + 82 * S), (gx - 42 * S, gy + 42 * S), (gx - 58 * S, gy - 10 * S)
    O = (gx, gy + 2 * S)
    for pts, c1, c2, a in [
        ([A, F, O], rgb("#e0fbff"), rgb("#67e8f9"), 245),
        ([A, B, O], rgb("#ffe0fb"), rgb("#f0abfc"), 245),
        ([F, E, O], rgb("#c4b5fd"), rgb("#7c3aed"), 245),
        ([B, Cc, O], rgb("#a5f3fc"), rgb("#38bdf8"), 245),
        ([E, D, O], rgb("#93c5fd"), rgb("#4f46e5"), 245),
        ([Cc, D, O], rgb("#f5d0fe"), rgb("#a855f7"), 245),
    ]:
        gem = gradient_polygon(gem, pts, c1, c2, alpha=a)
    dgem = ImageDraw.Draw(gem)
    for p in (A, B, Cc, D, E, F):
        dgem.line([O, p], fill=rgba(rgb("#ffffff"), 180), width=2 * S)
    dgem.line([A, B, Cc, D, E, F, A], fill=rgb("#ffffff"), width=4 * S, joint="curve")
    gem = add_glow(gem, (gx, gy), 70 * S, rgb("#a5f3fc"), 150, 40 * S)
    gem = add_glow(gem, (gx, gy), 40 * S, rgb("#ffffff"), 150, 20 * S)
    img = Image.alpha_composite(img, gem.filter(ImageFilter.GaussianBlur(0.2 * S)))
    # сам подарок со свечением
    img = finish_layer(img, gift, 44, 0.8)
    # блики
    img = draw_sparkle(img, (cx - 190 * S, cy - 150 * S), 26 * S, rgb("#ffe9a8"))
    img = draw_sparkle(img, (cx + 200 * S, cy + 70 * S), 20 * S, rgb("#c4b5fd"))
    img = draw_sparkle(img, (cx + 150 * S, cy - 250 * S), 16 * S, rgb("#ffffff"))

    # нижняя подпись
    d = ImageDraw.Draw(img)
    f_foot = font(FONT_MED, 17 * S)
    tracked = tracked_mask(W, H, (972 * S, 656 * S), "ZETA GIFT · NFT COLLECTION", f_foot, 5 * S)
    img = paste_gradient_mask(img, tracked, rgb("#ffe9a8"), rgb("#b794f4"))

    # виньетка
    img = add_ellipse_glow(img, (-W * 0.2, -H * 0.3, W * 0.35, H * 0.35), rgb("#000000"), 70, W * 0.12)
    img = img.resize((BW, BH), Image.Resampling.LANCZOS).convert("RGB")
    img.save(out, "PNG", optimize=True)
    print("saved", out, out.stat().st_size // 1024, "KB")



# ---------------------------------------------------------------- экран выбора подарка (сетка 2×3 с кубиками)

DICE_PIPS = {
    1: [(0.50, 0.50)],
    2: [(0.27, 0.27), (0.73, 0.73)],
    3: [(0.27, 0.27), (0.50, 0.50), (0.73, 0.73)],
    4: [(0.27, 0.27), (0.73, 0.27), (0.27, 0.73), (0.73, 0.73)],
    5: [(0.27, 0.27), (0.73, 0.27), (0.50, 0.50), (0.27, 0.73), (0.73, 0.73)],
    6: [(0.27, 0.25), (0.73, 0.25), (0.27, 0.50), (0.73, 0.50), (0.27, 0.75), (0.73, 0.75)],
}


def draw_dice_face(img: Image.Image, cx: int, cy: int, size: int, number: int):
    """Белый игральный кубик с точками (1–6) по центру (cx, cy)."""
    x0, y0 = cx - size // 2, cy - size // 2
    x1, y1 = x0 + size, y0 + size
    # тень + свечение
    img = add_ellipse_glow(img, (x0 - 10 * S, y0 + 4 * S, x1 + 10 * S, y1 + 20 * S), rgb("#000000"), 130, 10 * S)
    img = gradient_rrect(img, (x0, y0, x1, y1), int(size * 0.20), rgb("#ffffff"), rgb("#ddd4f5"),
                         outline=rgb("#17102a"), width=max(3, int(size * 0.065)))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # верхний блик
    d.rounded_rectangle((x0 + size * 0.16, y0 + size * 0.10, x1 - size * 0.16, y0 + size * 0.22),
                        radius=int(size * 0.05), fill=rgba(rgb("#ffffff"), 170))
    r = size * 0.085
    for px, py in DICE_PIPS[number]:
        cxp = x0 + size * px
        cyp = y0 + size * py
        d.ellipse((cxp - r, cyp - r, cxp + r, cyp + r), fill=rgb("#17102a"))
        d.ellipse((cxp - r * 0.45, cyp - r * 0.55, cxp - r * 0.02, cyp - r * 0.12), fill=rgba(rgb("#5b4b8a"), 190))
    return Image.alpha_composite(img, layer)


def make_board(out: Path):
    """Стартовый экран: 6 подарков сеткой 2×3, под каждым — кубик с его номером."""
    BW, BH = 1280, 960
    W, H = BW * S, BH * S
    img = vertical_gradient((W, H), rgb("#07060f"), rgb("#130a27"))
    img = add_glow(img, (W * 0.5, H * 0.52), W * 0.42, rgb("#7c3aed"), 120, W * 0.16)
    img = add_glow(img, (W * 0.08, H * 0.05), W * 0.22, rgb("#f59e0b"), 60, W * 0.11)
    img = add_glow(img, (W * 0.92, H * 0.95), W * 0.24, rgb("#22d3ee"), 55, W * 0.12)
    img = add_grid(img, 64 * S, rgb("#8b5cf6"), alpha=14, width=1 * S)
    img = add_particles(img, 110, [rgb("#ffe9a8"), rgb("#c4b5fd"), rgb("#7dd3fc"), (255, 255, 255)], seed=77,
                        max_r=4 * S, avoid=[(0, 0, W, 155 * S)])
    # рамка
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    m = 22 * S
    d.rounded_rectangle((m, m, W - m, H - m), radius=26 * S, outline=rgba(rgb("#f5c35a"), 90), width=2 * S)
    m2 = 34 * S
    d.rounded_rectangle((m2, m2, W - m2, H - m2), radius=18 * S, outline=rgba(rgb("#c4b5fd"), 45), width=1 * S)
    L = 40 * S
    for cx, cy, dx, dy in [(m2, m2, 1, 1), (W - m2, m2, -1, 1), (m2, H - m2, 1, -1), (W - m2, H - m2, -1, -1)]:
        d.line([(cx, cy + dy * L), (cx, cy), (cx + dx * L, cy)], fill=rgba(rgb("#ffe9a8"), 220), width=3 * S, joint="curve")
    img = Image.alpha_composite(img, layer)

    # шапка
    f_title = font(FONT_BOLD, 58 * S)
    title_mask = tracked_mask(W, H, (W / 2, 38 * S), "ZETA GIFT", f_title, 7 * S)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (W, H), (0, 0, 0, 180)), (0, 0), title_mask)
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(8 * S)))
    img = paste_gradient_mask(img, title_mask, rgb("#ffffff"), rgb("#f6c453"), glow_color=rgb("#f59e0b"), glow_radius=20 * S)
    f_sub = font(FONT_MED, 19 * S)
    sub_mask = tracked_mask(W, H, (W / 2, 112 * S), "БРОСЬ КУБИК · ВЫБЕРИ СВОЙ ПОДАРОК", f_sub, 4 * S)
    img = paste_gradient_mask(img, sub_mask, rgb("#ffe9a8"), rgb("#c4b5fd"))
    # линии по бокам подзаголовка
    d = ImageDraw.Draw(img)
    d.line([(90 * S, 124 * S), (360 * S, 124 * S)], fill=rgba(rgb("#f5c35a"), 130), width=2 * S)
    d.line([(920 * S, 124 * S), (1190 * S, 124 * S)], fill=rgba(rgb("#f5c35a"), 130), width=2 * S)

    # плитки 2×3
    tile_w, tile_h, gap_x, gap_y = 384, 368, 22, 18
    left = (BW - (3 * tile_w + 2 * gap_x)) // 2
    top = 156
    thumb = 204  # размер превью карточки
    for n in range(1, 7):
        st = GIFT_STYLES[n]
        col_i = (n - 1) % 3
        row_i = (n - 1) // 3
        x = left + col_i * (tile_w + gap_x)
        y = top + row_i * (tile_h + gap_y)
        cx = x + tile_w // 2
        # свечение под плиткой
        img = add_ellipse_glow(img, ((x + 40) * S, (y + 50) * S, (x + tile_w - 40) * S, (y + tile_h - 40) * S),
                               st["glow"], 42, 42 * S)
        # фон плитки
        tile_top = mix(rgb("#1b1233"), st["bg_bot"], 0.45)
        tile_bot = rgb("#0c0918")
        img = gradient_rrect(img, (x * S, y * S, (x + tile_w) * S, (y + tile_h) * S), 28 * S,
                             tile_top, tile_bot, outline=st["glow"], width=2 * S)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer)
        dl.rounded_rectangle(((x + 8) * S, (y + 8) * S, (x + tile_w - 8) * S, (y + tile_h - 8) * S),
                             radius=22 * S, outline=rgba(st["c1"], 70), width=1 * S)
        img = Image.alpha_composite(img, layer)
        # превью карточки подарка
        card = Image.open(ASSETS / f"gift_{n}.png").convert("RGBA").resize((thumb * S, thumb * S), Image.Resampling.LANCZOS)
        cmask = Image.new("L", (thumb * S, thumb * S), 0)
        ImageDraw.Draw(cmask).rounded_rectangle((0, 0, thumb * S - 1, thumb * S - 1), radius=22 * S, fill=255)
        card.putalpha(cmask)
        tx = (cx - thumb // 2) * S
        ty = (y + 14) * S
        # тень под картинкой
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh.paste(Image.new("RGBA", card.size, rgba(rgb("#000000"), 190)), (tx, ty + 8 * S), cmask)
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(9 * S)))
        img.alpha_composite(card, (tx, ty))
        # рамка превью
        fr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(fr).rounded_rectangle((tx, ty, tx + thumb * S - 1, ty + thumb * S - 1),
                                             radius=22 * S, outline=rgba(st["c1"], 200), width=2 * S)
        img = Image.alpha_composite(img, fr)
        # кубик с номером подарка
        img = draw_dice_face(img, cx * S, (y + 272) * S, 74 * S, n)
        # название подарка
        f_name = font(FONT_BOLD, 19 * S)
        name_mask = tracked_mask(W, H, (cx * S, (y + 319) * S), st["title"], f_name, 1.6 * S)
        img = paste_gradient_mask(img, name_mask, st["c1"], (255, 255, 255))

    # лёгкая виньетка
    img = add_ellipse_glow(img, (-W * 0.2, -H * 0.3, W * 0.35, H * 0.35), rgb("#000000"), 70, W * 0.12)
    img = img.resize((BW, BH), Image.Resampling.LANCZOS).convert("RGB")
    img.save(out, "PNG", optimize=True)
    print("saved", out, out.stat().st_size // 1024, "KB")


def main():
    for n in range(1, 7):
        make_gift(n, ASSETS / f"gift_{n}.png")
    make_board(ASSETS / "welcome.png")


if __name__ == "__main__":
    main()
