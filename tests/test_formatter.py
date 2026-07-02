from whisperclaudio.formatter import (
    apply_corrections,
    apply_dictionary,
    format_text,
    remove_fillers,
    tidy,
)


def test_removes_fillers():
    assert format_text("um, so I think, uh, we should ship it") == (
        "So I think, we should ship it"
    )


def test_filler_not_removed_inside_words():
    assert "umbrella" in format_text("bring an umbrella")
    assert "era" in format_text("a new era")


def test_correction_drops_retracted_clause():
    assert format_text("send it Tuesday, no wait, Wednesday") == "Wednesday"


def test_scratch_that():
    out = format_text("meet at five. scratch that, meet at six")
    assert out == "Meet at six"


def test_dictionary_replacement_case_insensitive():
    d = {"figma": "Figma", "cloud code": "Claude Code"}
    out = format_text("open figma and ask cloud code", dictionary=d)
    assert out == "Open Figma and ask Claude Code"


def test_dictionary_respects_word_boundaries():
    out = apply_dictionary("configmap stays", {"figma": "Figma"})
    assert out == "configmap stays"


def test_tidy_fixes_spacing_and_caps():
    assert tidy("hello ,world .this is fine") == "Hello, world. This is fine"


def test_standalone_i_capitalized():
    assert format_text("i think i'm ready") == "I think I'm ready"


def test_empty_input():
    assert format_text("") == ""


def test_no_leading_punctuation_after_removals():
    # A leading filler leaves ", so..." behind; tidy must clean it up.
    assert not format_text("um, hello there").startswith(",")


def test_remove_fillers_unit():
    assert remove_fillers("uh huh?") == "huh?"  # only exact filler words go


def test_apply_corrections_unit():
    assert apply_corrections("a, i mean, b") == "b"
