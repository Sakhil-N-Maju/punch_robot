from textnorm import fix_transcript, for_speech


def test_titles_and_departments():
    assert for_speech("Dr. Sarika, HOD of AI & DS") == (
        "Doctor Sarika, head of department of A I and Data Science")


def test_money_phone_email():
    assert for_speech("Fee is ₹1,10,000.") == "Fee is 110000 rupees."
    assert for_speech("+91 9880855302") == "plus 9 1, 9 8 8 0 8, 5 5 3 0 2"
    assert for_speech("mail info@adishankara.ac.in") == "mail info at adishankara dot ac dot in"


def test_markdown_lines_and_ranges():
    assert for_speech("**Library**\n• 9:00 – 4:00") == "Library. 9:00 to 4:00"


def test_pronunciation_is_spoken_only_for_the_name():
    assert for_speech("Welcome to Adi Shankara Institute.") == "Welcome to Ah dee Shung kuh ruh Institute."
    assert for_speech("info@adishankara.ac.in") == "info at adishankara dot ac dot in"


def test_spelled_letters_are_joined():
    assert fix_transcript("who is the h o d of c s e") == "who is the hod of cse"
    assert fix_transcript("i see the class") == "i see the class"


def test_mood_and_loudness():
    from speaking_pub import envelope
    from textnorm import mood_of

    assert mood_of("Hello! Welcome.") == "happy"
    assert mood_of("Sorry, I don't know that.") == "sorry"
    assert mood_of("The library is on the first floor.") == "neutral"
    loud = (b"\x00\x40" * 800) + (b"\x00\x00" * 800)
    assert envelope(loud, 16000) == [1.0, 0.0]
