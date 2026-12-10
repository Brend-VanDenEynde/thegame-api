import pytest

from app.summarizer import split_sentences, summarize

TEXT = (
    "Cats are small animals. Cats like to sleep all day. Dogs bark loudly. "
    "Cats and dogs are common pets. The weather is nice."
)


def test_returns_requested_number_of_sentences_in_original_order():
    result = summarize(TEXT, 2)
    sentences = split_sentences(result)
    assert len(sentences) == 2
    original = split_sentences(TEXT)
    assert [original.index(s) for s in sentences] == sorted(original.index(s) for s in sentences)


def test_empty_and_whitespace_text():
    assert summarize("", 3) == ""
    assert summarize("   \n\t ", 3) == ""


def test_fewer_sentences_than_requested_returns_all():
    text = "First sentence. Second sentence."
    assert summarize(text, 5) == text


def test_single_sentence():
    assert summarize("Just one sentence here.", 3) == "Just one sentence here."


def test_text_without_punctuation():
    assert summarize("no punctuation at all in this text", 3) == "no punctuation at all in this text"


def test_newline_separated_text_without_punctuation_is_split():
    text = "alpha beta\ngamma delta\nepsilon zeta\neta theta"
    assert len(split_sentences(text)) == 4
    assert len(summarize(text, 2).split()) == 4  # two of the four 2-word lines


def test_only_symbols_does_not_crash():
    assert summarize("!!! ??? ... ### $$$", 1) != ""


def test_invalid_max_sentences():
    with pytest.raises(ValueError):
        summarize(TEXT, 0)


def test_deterministic():
    assert summarize(TEXT, 2) == summarize(TEXT, 2)
