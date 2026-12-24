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


def test_spelled_letters_are_joined():
    assert fix_transcript("who is the h o d of c s e") == "who is the hod of cse"
    assert fix_transcript("i see the class") == "i see the class"
