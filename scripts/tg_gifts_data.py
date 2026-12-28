"""Шесть реальных коллекционных подарков Telegram (t.me/nft), которые показываются в ZETA GIFT.

Здесь единый источник правды: номер грани кубика, slug страницы t.me/nft, название,
описание для карточки/БД и кадр анимации модели, который берётся для постера.
Файлы `assets/tg_gifts/<slug>.png` получаются скриптом `scripts/fetch_tg_gifts.py`.
"""

GIFTS = [
    {
        "number": 1,
        "slug": "PlushPepe-1",
        "name": "Плюш Пепе",
        "name_en": "Plush Pepe",
        "title": "ПЛЮШ ПЕПЕ",
        "description": (
            "Плюш Пепе (Plush Pepe) — легендарный коллекционный подарок Telegram: "
            "оранжевый плюшевый лягушонок с сердцем в лапках."
        ),
        "frame_pos": 0.35,
    },
    {
        "number": 2,
        "slug": "DurovsCap-1",
        "name": "Кепка Дурова",
        "name_en": "Durov’s Cap",
        "title": "КЕПКА ДУРОВА",
        "description": (
            "Кепка Дурова (Durov’s Cap) — культовый коллекционный подарок Telegram. "
            "Чёрная кепка с фирменной эмблемой — символ эпохи."
        ),
        "frame_pos": 0.20,
    },
    {
        "number": 3,
        "slug": "ScaredCat-1",
        "name": "Испуганный кот",
        "name_en": "Scared Cat",
        "title": "ИСПУГАННЫЙ КОТ",
        "description": (
            "Испуганный кот (Scared Cat) — мистический чёрный кот с неоновыми глазами "
            "из коллекции подарков Telegram."
        ),
        "frame_pos": 0.20,
    },
    {
        "number": 4,
        "slug": "JellyBunny-1",
        "name": "Желейный зайчик",
        "name_en": "Jelly Bunny",
        "title": "ЖЕЛЕЙНЫЙ ЗАЙЧИК",
        "description": (
            "Желейный зайчик (Jelly Bunny) — яркий полупрозрачный зайчик-желе "
            "из коллекции подарков Telegram: переливается всеми цветами."
        ),
        "frame_pos": 0.20,
    },
    {
        "number": 5,
        "slug": "EternalRose-1",
        "name": "Вечная роза",
        "name_en": "Eternal Rose",
        "title": "ВЕЧНАЯ РОЗА",
        "description": (
            "Вечная роза (Eternal Rose) — роза под стеклянным куполом из коллекции "
            "подарков Telegram. Красивый подарок, который не завянет."
        ),
        "frame_pos": 0.50,
    },
    {
        "number": 6,
        "slug": "AstralShard-1",
        "name": "Астральный осколок",
        "name_en": "Astral Shard",
        "title": "АСТРАЛЬНЫЙ ОСКОЛОК",
        "description": (
            "Астральный осколок (Astral Shard) — сияющий ледяной кристалл из коллекции "
            "подарков Telegram: грани переливаются на свету."
        ),
        "frame_pos": 0.35,
    },
]

BY_NUMBER = {g["number"]: g for g in GIFTS}
