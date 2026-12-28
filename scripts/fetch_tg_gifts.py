"""Скачивает постеры реальных коллекционных подарков Telegram с их официальных страниц.

Для каждого подарка из `scripts/tg_gifts_data.py` скрипт открывает `https://t.me/nft/<slug>`,
достаёт ссылку на официальную анимированную 3D-модель подарка (TGS, отдаётся Telegram
только для этой страницы), рендерит выбранный кадр в PNG 512×512 и кладёт результат в
`assets/tg_gifts/<slug>.png`. Карточки `assets/gift_N.png` и экран выбора
`assets/welcome.png` затем собирает `scripts/generate_assets.py` (ему нужен только Pillow).

Запуск:
    pip install pillow rlottie-python
    python scripts/fetch_tg_gifts.py

Требуется доступ в интернет к t.me и cdn*.telesco.pe. Готовые PNG уже лежат в репозитории,
поэтому обычно запускать этот скрипт не нужно — только чтобы обновить подарки.
"""
import html
import re
import tempfile
import urllib.request
from pathlib import Path

from rlottie_python import LottieAnimation

from tg_gifts_data import GIFTS

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "tg_gifts"
UA = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}
SIZE = 512


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def fetch_page(slug: str) -> str:
    data = fetch(f"https://t.me/nft/{slug}")
    return data.decode("utf-8", "ignore")


def parse_source(page: str, slug: str) -> dict:
    """Вытаскивает из страницы официальной подарок: название, атрибуты и ссылку на TGS-модель."""
    title = re.search(r'<meta property="og:title" content="([^"]*)"', page)
    desc = re.search(r'<meta property="og:description" content="([^"]*)"', page, re.S)
    tgs = re.search(r'srcset="(https://[^"]*sticker\.tgs\?token=[^"]+)"', page)
    if not tgs:
        raise RuntimeError("На странице не найдена ссылка на модель подарка (sticker.tgs)")
    return {
        "title": html.unescape(title.group(1)) if title else "",
        "attributes": html.unescape(desc.group(1)).strip() if desc else "",
        "tgs_url": html.unescape(tgs.group(1)),
        "page_url": f"https://t.me/nft/{slug}",
    }


def render_poster(tgs_path: Path, out_path: Path, frame_pos: float):
    anim = LottieAnimation.from_tgs(str(tgs_path))
    total = anim.lottie_animation_get_totalframe()
    frame = min(total - 1, max(0, int(total * frame_pos)))
    frame_img = anim.render_pillow_frame(frame_num=frame, width=SIZE, height=SIZE).convert("RGBA")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    frame_img.save(out_path, "PNG", optimize=True)


def main():
    for gift in GIFTS:
        slug = gift["slug"]
        out_path = OUT_DIR / f"{slug}.png"
        page = fetch_page(slug)
        source = parse_source(page, slug)
        with tempfile.TemporaryDirectory() as tmp:
            tgs_path = Path(tmp) / f"{slug}.tgs"
            tgs_path.write_bytes(fetch(source["tgs_url"]))
            render_poster(tgs_path, out_path, gift["frame_pos"])
        print(
            f"#{gift['number']} {gift['name']}: {out_path.relative_to(ROOT)} "
            f"({out_path.stat().st_size // 1024} KB) ← {source['page_url']} "
            f"[{source['title']}]"
        )


if __name__ == "__main__":
    main()
