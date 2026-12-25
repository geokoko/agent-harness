def word_count(text):
    """The number of words in the text. Words are separated by any run of whitespace."""
    return len(text.split(" ")) if text.strip() else 0


def longest_word(text):
    return max(text.split(), key=len, default="")
