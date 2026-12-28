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


if __name__ == "__main__":
    unittest.main()
