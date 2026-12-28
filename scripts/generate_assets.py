"""
Генератор премиальных ассетов ZETA GIFT: экран выбора подарка с кубиками + 6 карточек.

В центре карточек — реальные рендеры коллекционных подарков Telegram из assets/tg_gifts/
(их скачивает scripts/fetch_tg_gifts.py с официальных страниц t.me/nft). Вокруг — тёмные
неоново-золотые рамки, свечения, частицы и подписи; экран выбора собирается из готовых
карточек. Запуск (нужен Pillow):
    pip install pillow
    python scripts/generate_assets.py

Результат: assets/welcome.png и assets/gift_1.png ... assets/gift_6.png.
"""
import math
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from tg_gifts_data import BY_NUMBER as TG_GIFTS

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
        "bg_top": rgb("#140d06"), "bg_bot": rgb("#2c1706"),
        "c1": rgb("#ffe3a3"), "c2": rgb("#ff9a3c"), "deep": rgb("#8a4a0c"),
        "glow": rgb("#ff8a2a"), "glow2": rgb("#34d399"),
        "title": TG_GIFTS[1]["title"], "render": TG_GIFTS[1]["slug"], "num": "01",
    },
    2: {
        "bg_top": rgb("#080f0c"), "bg_bot": rgb("#10221b"),
        "c1": rgb("#d9ffe8"), "c2": rgb("#5eead4"), "deep": rgb("#115e52"),
        "glow": rgb("#10b981"), "glow2": rgb("#a7f3d0"),
        "title": TG_GIFTS[2]["title"], "render": TG_GIFTS[2]["slug"], "num": "02",
    },
    3: {
        "bg_top": rgb("#0c0716"), "bg_bot": rgb("#1c0b30"),
        "c1": rgb("#f0c2ff"), "c2": rgb("#c084fc"), "deep": rgb("#54188c"),
        "glow": rgb("#a855f7"), "glow2": rgb("#f472b6"),
        "title": TG_GIFTS[3]["title"], "render": TG_GIFTS[3]["slug"], "num": "03",
    },
    4: {
        "bg_top": rgb("#07130d"), "bg_bot": rgb("#0d241a"),
        "c1": rgb("#d9ffe8"), "c2": rgb("#4ade80"), "deep": rgb("#166534"),
        "glow": rgb("#22c55e"), "glow2": rgb("#38bdf8"),
        "title": TG_GIFTS[4]["title"], "render": TG_GIFTS[4]["slug"], "num": "04",
    },
    5: {
        "bg_top": rgb("#140811"), "bg_bot": rgb("#2a0d1c"),
        "c1": rgb("#ffd1e3"), "c2": rgb("#fb7185"), "deep": rgb("#8a1c3c"),
        "glow": rgb("#f43f5e"), "glow2": rgb("#f59e0b"),
        "title": TG_GIFTS[5]["title"], "render": TG_GIFTS[5]["slug"], "num": "05",
    },
    6: {
        "bg_top": rgb("#070b16"), "bg_bot": rgb("#101a2e"),
        "c1": rgb("#dbeafe"), "c2": rgb("#93c5fd"), "deep": rgb("#1e3a8a"),
        "glow": rgb("#60a5fa"), "glow2": rgb("#c4b5fd"),
        "title": TG_GIFTS[6]["title"], "render": TG_GIFTS[6]["slug"], "num": "06",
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
    small_text = "TELEGRAM COLLECTIBLE"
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


# --- реальные подарки Telegram (официальные рендеры моделей с t.me/nft) ---

def draw_real_gift(img: Image.Image, st: dict) -> Image.Image:
    """Кладёт в центр карточки официальный рендер коллекционного подарка Telegram
    (PNG из assets/tg_gifts/), с свечением, подиумом, тенью и искрами."""
    W = img.size[0]
    render_path = ASSETS / "tg_gifts" / f"{st['render']}.png"
    if not render_path.is_file():
        raise FileNotFoundError(
            f"Нет рендера {render_path}. Запусти: python scripts/fetch_tg_gifts.py"
        )
    art = Image.open(render_path).convert("RGBA")
    size = 620 * S
    cx = W // 2
    top = 150 * S
    # мягкое свечение в цвет подарка + затемнение под моделью
    img = add_ellipse_glow(img, (cx - 270 * S, top + 120 * S, cx + 270 * S, top + 600 * S),
                           st["glow"], 95, 130 * S)
    img = add_ellipse_glow(img, (cx - 220 * S, top + 470 * S, cx + 220 * S, top + 640 * S),
                           rgb("#000000"), 160, 46 * S)
    # подиум-голограмма под подарком
    ped = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    dp = ImageDraw.Draw(ped)
    py = top + size - 34 * S
    dp.ellipse((cx - 232 * S, py - 30 * S, cx + 232 * S, py + 30 * S), outline=rgba(st["c1"], 140), width=3 * S)
    dp.ellipse((cx - 178 * S, py - 19 * S, cx + 178 * S, py + 19 * S), outline=rgba(st["glow"], 110), width=2 * S)
    dp.ellipse((cx - 110 * S, py - 10 * S, cx + 110 * S, py + 10 * S), fill=rgba(st["glow"], 36))
    img = Image.alpha_composite(img, ped.filter(ImageFilter.GaussianBlur(0.6 * S)))
    # тень от подарка + сам рендер
    art = art.resize((size, size), Image.Resampling.LANCZOS)
    shadow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", art.size, rgba(rgb("#000000"), 170)),
                 (cx - size // 2, top + 20 * S), art.getchannel("A"))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(16 * S)))
    img.alpha_composite(art, (cx - size // 2, top))
    # искры вокруг подарка
    for dx, dy, r, col, alpha in [
        (-238, 150, 22, st["c1"], 235),
        (232, 212, 17, (255, 255, 255), 215),
        (-206, 470, 14, st["glow2"], 220),
        (226, 500, 20, st["c1"], 205),
        (176, 120, 12, (255, 255, 255), 190),
    ]:
        img = draw_sparkle(img, (cx + dx * S, top + dy * S), r * S, col, alpha)
    return img


def make_gift(number: int, out: Path):
    st = GIFT_STYLES[number]
    img = card_base(number)
    W = img.size[0]
    img = draw_real_gift(img, st)
    # название реального подарка и подпись коллекции
    f_name = font(FONT_BOLD, 44 * S)
    name_mask = tracked_mask(W, W, (W / 2, 832 * S), st["title"], f_name, 2.4 * S)
    img = paste_gradient_mask(img, name_mask, st["c1"], (255, 255, 255),
                              glow_color=st["glow"], glow_radius=16 * S)
    f_sub = font(FONT_MED, 17 * S)
    sub_mask = tracked_mask(W, W, (W / 2, 887 * S), "TELEGRAM COLLECTIBLE GIFT", f_sub, 5 * S)
    img = paste_gradient_mask(img, sub_mask, rgb("#e9e4ff"), rgb("#9a93b3"))
    # виньетка
    img = add_ellipse_glow(img, (-W * 0.25, -W * 0.25, W * 0.45, W * 0.45), rgb("#000000"), 80, W * 0.25)
    img = add_ellipse_glow(img, (W * 0.55, W * 0.55, W * 1.25, W * 1.25), rgb("#000000"), 80, W * 0.25)
    img = img.resize((1024, 1024), Image.Resampling.LANCZOS).convert("RGB")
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
