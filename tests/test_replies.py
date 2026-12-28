import unittest

import replies


class TestEscaping(unittest.TestCase):
    def test_step1_task_escapes_html(self):
        text = replies.step1_task("<script> & Co", deadline="12:30")
        self.assertNotIn("<script>", text)
        self.assertIn("&lt;script&gt; &amp; Co", text)
        self.assertIn("12:30", text)

    def test_step2_task_escapes_html(self):
        text = replies.step2_task("a < b > c")
        self.assertIn("a &lt; b &gt; c", text)
        self.assertNotIn("a < b > c", text)

    def test_gift_assigned_escapes_name_and_description(self):
        text = replies.gift_assigned("<b>Gift</b>", "1 < 2 & 3 > 2")
        self.assertIn("&lt;b&gt;Gift&lt;/b&gt;", text)
        self.assertIn("1 &lt; 2 &amp; 3 &gt; 2", text)

    def test_moderation_captions_escape_task_text(self):
        caption = replies.moderation_caption_step1("@user", "x < y")
        self.assertIn("x &lt; y", caption)
        self.assertIn("@user", caption)
        caption2 = replies.moderation_caption_step2("@user", "a & b", 10)
        self.assertIn("a &amp; b", caption2)
        self.assertIn("10", caption2)

    def test_not_subscribed_list_escapes_names(self):
        text = replies.not_subscribed_list(["A & B", "<Channel>"])
        self.assertIn("A &amp; B", text)
        self.assertIn("&lt;Channel&gt;", text)

    def test_active_task_reminder_with_photo_count(self):
        text = replies.active_task_reminder("hi < there", photo_count=3)
        self.assertIn("hi &lt; there", text)
        self.assertIn("3", text)


class TestProgress(unittest.TestCase):
    def test_progress_bar_bounds(self):
        self.assertEqual(replies.progress_bar(0, 10), "▱" * 10)
        self.assertEqual(replies.progress_bar(10, 10), "▰" * 10)
        self.assertEqual(replies.progress_bar(15, 10), "▰" * 10)
        self.assertEqual(replies.progress_bar(-3, 10), "▱" * 10)

    def test_step2_progress_contains_counter(self):
        text = replies.step2_progress(4, 10)
        self.assertIn("4/10", text)
        self.assertIn("▰▰▰▰▱▱▱▱▱▱", text)

    def test_step2_duplicate_contains_counter(self):
        text = replies.step2_duplicate(2, 10)
        self.assertIn("2/10", text)
        self.assertIn("не считается", text)

    def test_step2_album_summary_full_album(self):
        text = replies.step2_album_summary(10, 10)
        self.assertIn("10/10", text)
        self.assertIn("▰▰▰▰▰▰▰▰▰▰", text)
        self.assertNotIn("Осталось", text)

    def test_step2_album_summary_shows_missing_and_duplicates(self):
        text = replies.step2_album_summary(8, 10, duplicates=1)
        self.assertIn("8/10", text)
        self.assertIn("Дубликатов не засчитано: <b>1</b>", text)
        self.assertIn("Осталось прислать ещё <b>2</b>", text)


class TestPremiumStyle(unittest.TestCase):
    def test_welcome_fits_photo_caption(self):
        # подпись к фото в Telegram — не длиннее 1024 символов
        self.assertLessEqual(len(replies.WELCOME), 1024)
        self.assertIn("ZETA GIFT", replies.WELCOME)
        self.assertIn("Брось кубик и получи подарок", replies.WELCOME)
        self.assertIn("<blockquote>", replies.WELCOME)
        self.assertIn(replies.DIVIDER, replies.WELCOME)

    def test_gift_assigned_shows_number(self):
        text = replies.gift_assigned("Плюш Пепе", "Описание подарка", number=1)
        self.assertIn("Успешно, вы успели", text)
        self.assertIn("подарок №1", text)
        self.assertIn("<b>Плюш Пепе</b>", text)
        self.assertNotIn("Плюш Пепе #1", text)
        self.assertIn("Вам выпал подарок", text)

    def test_gift_fallback_shows_lot_number(self):
        text = replies.gift_assigned_fallback(4)
        self.assertIn("Подарок №4", text)
        self.assertIn("Вам выпал подарок", text)

    def test_reviews_card_shows_counts(self):
        text = replies.reviews_card(total=42, given=7)
        self.assertIn("42", text)
        self.assertIn("7", text)
        self.assertIn("ОТЗЫВЫ", text)

    def test_key_texts_use_card_style(self):
        texts = [
            replies.step1_task("x"),
            replies.step2_task("x"),
            replies.STEP3_SPONSORS,
            replies.ALL_CHECKS_PASSED,
            replies.GIFT_ASSIGNED_REMINDER,
            replies.manager_notify("@user", 1),
            replies.manager_instructions(50),
            replies.rejected_retry(2),
            replies.TASK_TIMEOUT,
        ]
        for text in texts:
            self.assertIn(replies.DIVIDER, text)
            self.assertIn("<b>", text)

    def test_gift_card_messages_under_caption_limit(self):
        long_name = "Астральный осколок"
        long_desc = (
            "Астральный осколок (Astral Shard) — сияющий ледяной кристалл из коллекции "
            "подарков Telegram: грани переливаются на свету."
        )
        self.assertLessEqual(len(replies.gift_assigned(long_name, long_desc, number=6)), 1024)
        self.assertLessEqual(len(replies.moderation_caption_step2("@user", "текст", 10)), 1024)


if __name__ == "__main__":
    unittest.main()
