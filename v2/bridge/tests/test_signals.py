import pytest

from drift_bridge import signals


@pytest.mark.parametrize("before, after", [
    ("Déjà  vu\n", "Déjà vu"),
    ("“Don’t Stop” – Live…", '"Don\'t Stop" - Live...'),
    ("Sigur Rós & Björk", "Sigur Rós & Björk"),
    ("Łukasz Dvořák", "Lukasz Dvorák"),
    ("Dinner? 🍝👨‍👩‍👧", "Dinner?"),
    ("You paid €5", "You paid EUR 5"),
    ("東京 Nights", "Nights"),
    ("ＡＢＣ １２", "ABC 12"),
    ("a\u200bb\x07c", "abc"),
])
def test_text_is_put_into_letters_the_display_has(before, after):
    assert signals.plain(before, 95) == after


def test_long_text_is_cut_between_words_and_never_inside_a_letter():
    cut = signals.plain("The quick brown fox jumps over the lazy dog, again and again", 47)
    assert cut == "The quick brown fox jumps over the lazy dog..."
    for most in range(8, 40):
        cut = signals.plain("é" * 60, most)
        assert len(cut.encode()) <= most and cut.endswith("é...")


def test_a_song_nobody_can_spell_still_has_a_title():
    assert signals.media("初恋", "宇多田ヒカル")["title"] == "music"
    assert signals.media("初恋", "Hikaru Utada") == {"type": "media", "playing": True, "title": "Hikaru Utada"}


def test_a_stream_without_an_end_has_no_position():
    signal = signals.media("Radio", "", 12, 0)
    assert "position" not in signal and "length" not in signal
