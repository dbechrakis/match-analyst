from core.data import decode_escapes


def test_literal_unicode_escapes_become_characters():
    assert decode_escapes("L. San\\u00e9") == "L. Sané"
    assert decode_escapes("B. D\\u017eemaili") == "B. Džemaili"


def test_plain_and_already_decoded_names_are_unchanged():
    assert decode_escapes("O. Giroud") == "O. Giroud"
    assert decode_escapes("T. Müller") == "T. Müller"
