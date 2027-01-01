"""guards.py -- the check that lets a language model onto this kiosk at all.

These are the most important tests in the module. Every case below is a real
way a small quantized model gets a number wrong: a transposed digit in a phone
number, a rounded count, a year that is close but not right, a plausible email
at the right domain. If one of these stops failing, the safety argument in
README.md is no longer true and the claim has to be withdrawn, not the test.
"""

import guards

CONTEXT = (
    "ASIET general contact numbers: 0484-2463825, 0484-2466066, 0484-2461933. "
    "Email: info@adishankara.ac.in. Fax: 0484-2463828. "
    "Admissions portal: admissions.adishankara.ac.in.\n"
    "ASIET UG Admissions phone number: +91 80866 60036.\n"
    "Adi Shankara Institute of Engineering and Technology (ASIET) is located "
    "at Vidya Bharathi Nagar, Mattoor, Kalady, Ernakulam District, Kerala "
    "683574. It was founded in 2001. The official website is "
    "www.adishankara.ac.in.\n"
    "Dr. Ramani Bai V is the Head of the Computer Science & Engineering "
    "department (CSE) at ASIET. The department has 21 faculty members.\n"
    "Funded research project: funded by MeitY, Government of India for "
    "₹2.99 Crore (2023, 3 years)."
)


def _assert_ok(answer):
    ok, bad = guards.verify_grounded(answer, CONTEXT)
    assert ok, f"expected grounded, got unsupported={bad}"


def _assert_rejected(answer, expect_claim=None):
    ok, bad = guards.verify_grounded(answer, CONTEXT)
    assert not ok, f"expected rejection for {answer!r}"
    if expect_claim:
        assert any(expect_claim in c for _, c in bad), \
            f"expected {expect_claim!r} among {bad}"


# --- answers that are genuinely supported ---------------------------------

def test_accepts_phone_quoted_exactly():
    _assert_ok("You can reach the college on 0484-2463825.")


def test_accepts_phone_with_different_spacing():
    # Same digits, different formatting -- must not be a false alarm, or the
    # guard would reject most correct answers and make Punch useless.
    _assert_ok("Call UG Admissions on +918086660036.")


def test_accepts_year_and_count_from_context():
    _assert_ok("ASIET was founded in 2001 and CSE has 21 faculty members.")


def test_accepts_email_and_website():
    _assert_ok("Email info@adishankara.ac.in or visit www.adishankara.ac.in.")


def test_accepts_answer_with_no_numbers_at_all():
    _assert_ok("Dr. Ramani Bai V is the Head of the CSE department.")


def test_accepts_money_amount_from_context():
    _assert_ok("The project was funded by MeitY for ₹2.99 Crore.")


# --- the failures this guard exists to catch ------------------------------

def test_rejects_invented_phone_number():
    _assert_rejected("Please call the college on 0484-2463899.")


def test_rejects_transposed_digit_in_phone():
    # The single most likely model error, and the one the project's own
    # chatEngine.js header names: "Punch never invents a phone number".
    _assert_rejected("UG Admissions is on +91 80866 60063.")


def test_rejects_rounded_faculty_count():
    _assert_rejected("The CSE department has about 20 faculty members.", "20")


def test_rejects_wrong_founding_year():
    _assert_rejected("ASIET was founded in 2002.", "2002")


def test_rejects_plausible_invented_email():
    _assert_rejected("Write to admissions@adishankara.ac.in.")


def test_rejects_invented_percentage():
    _assert_rejected("The placement rate is 95%.")


def test_rejects_wrong_money_scale():
    # Same digits, wrong unit: crore vs lakh is a factor of 100 and exactly
    # the kind of slip a small model makes.
    _assert_rejected("The project was funded for ₹2.99 Lakh.")


def test_number_boundary_is_not_fooled_by_substring():
    # "20" appears inside "2001" and "2023" in the context. A naive substring
    # check would pass this; it must not.
    ok, _ = guards.verify_grounded("There are 20 departments.", CONTEXT)
    assert not ok


# --- sanitize -------------------------------------------------------------

def test_sanitize_strips_markdown_and_bullets():
    out = guards.sanitize("**The library** is open:\n- reference\n- digital")
    assert "*" not in out and "-" not in out.split()[0]
    assert out.startswith("The library")


def test_sanitize_strips_stacked_prefaces():
    out = guards.sanitize("Sure! Based on the provided facts, the library is open.")
    assert out == "The library is open."


def test_sanitize_leaves_a_real_answer_that_starts_like_a_preface():
    # "From ..." opens a legitimate answer far more often than a preamble;
    # stripping it would silently delete the opening hours from the reply.
    out = guards.sanitize("From 9am to 5pm, the library is open.")
    assert out == "From 9am to 5pm, the library is open."


def test_sanitize_never_returns_empty_for_a_preface_only_answer():
    # If the whole reply looked like a preface, keep it rather than emitting
    # an empty bubble -- answer.py's refusal path handles emptiness, and this
    # must not be the thing that creates it.
    assert guards.sanitize("Based on the facts,") != ""


def test_sanitize_truncates_on_a_sentence_boundary():
    long = ("The library is open. " * 40).strip()
    out = guards.sanitize(long, max_chars=100)
    assert len(out) <= 100
    assert out.endswith(".")


def test_sanitize_never_cuts_mid_word():
    out = guards.sanitize("Antidisestablishmentarianism " * 10, max_chars=50)
    assert not out.rstrip("…").endswith("Antidis")


# --- refusal detection ----------------------------------------------------

def test_detects_sentinel_refusal():
    assert guards.is_refusal("I_DONT_KNOW")


def test_detects_freetext_refusal():
    assert guards.is_refusal("I don't know, that isn't in the facts.")
    assert guards.is_refusal("Sorry, no information about that.")


def test_empty_answer_counts_as_refusal():
    assert guards.is_refusal("")
    assert guards.is_refusal("   ")


def test_real_answer_is_not_a_refusal():
    assert not guards.is_refusal("The Central Library has a digital section.")


def test_guards_extract_inr_and_rupees_money_and_reject_short_ungrounded_mask():
    ok, _ = guards.verify_grounded(
        "The hostel fee is INR 44,500.",
        "Annual hostel fee is INR 44,500 per year.",
    )
    assert ok
    ok, bad = guards.verify_grounded(
        "The hostel fee is rupees 99,000.",
        "Annual hostel fee is rupees 44,500 per year.",
    )
    assert not ok and any(cat == "money" for cat, _ in bad)


def test_a_general_answer_may_not_speak_for_the_college():
    # The small model once told a visitor this when asked about our buses.
    assert guards.claims_about_college("We do not provide real-time bus schedules or routes.")
    assert not guards.claims_about_college("We use machine learning to find patterns in data.")


def test_as_college_keeps_the_grammar_after_at_and_for():
    assert guards.as_college("The EEE department at ASIET has a solar plant.") == \
        "The EEE department at our college has a solar plant."
    assert guards.as_college("The ASIET patent list includes three.") == "Our patent list includes three."


def test_clean_general_drops_offers_of_more_help():
    assert guards.clean_general("If you need more details, feel free to ask!") == ""
    assert guards.clean_general("If you have a fever, drink water.") == "If you have a fever, drink water."


def test_a_misheard_college_name_is_still_our_college():
    # Said on the kiosk on 1 January 2027, in answer to "adi shangara have good infrastructure".
    assert guards.claims_about_college(
        "That is correct! Aditya Shangara has indeed been recognized for its excellent "
        "infrastructure and facilities within the engineering college.")
    assert not guards.claims_about_college("Aditya L1 is India's first mission to study the Sun.")
    from router import CAMPUS, GENERAL, Router
    for q in ("adi shangara have good infrastructure", "aditya sankara is good"):
        assert Router().classify(q)[0] == CAMPUS, q
    assert Router().classify("who is aditya roy kapur")[0] == GENERAL


def test_support_wants_the_whole_sentence_in_one_fact():
    # Replies the real model gave on 31 December 2026, with the facts it had.
    cse = ("Achievements of the CSE department at ASIET: NBA Accredited (valid till 31 Dec 2028); "
           "Third Prize in Kerala's First Quantum Hackathon 2026.")
    robotics = ("Achievements of the R&A department at ASIET: Team Source won 1st Position in NAVIG8 "
                "(IEEE RAS Day, Oct 2026); 2nd Prize at ILEAD 2026.")
    asked = "what is the quantum hackathon prize our students won"
    good = "Our CSE department won a third prize in Kerala's first quantum hackathon in 2026."
    bad = "The R&A team did not win any prize in that specific hackathon event."
    assert guards.support(good, [cse, robotics], asked) >= 0.7
    assert guards.support(bad, [cse, robotics], asked) < 0.7


def test_support_does_not_add_two_facts_together():
    facts = ["The library is open until 8 PM.", "The canteen serves breakfast and lunch."]
    assert guards.support("The library serves breakfast until lunch.", facts) < 0.7


def test_general_answers_may_not_volunteer_colleges_or_books():
    assert guards.names_extras("It is taught in colleges across Kerala like IIT Madras.", "what is vlsi")
    assert guards.names_extras('Use books like "GATE 2024: Complete Guide" by R.S. Aggarwal.', "how to prepare for gate")
    assert not guards.names_extras("Practise previous year questions regularly.", "how to prepare for gate")


def test_where_needs_a_place_in_the_answer():
    asked = "where is this lab"
    assert guards.misses_where("The AI labs are located in the Turing Lab, Hinton Lab and SI Lab.", asked)
    assert not guards.misses_where("It is on the first floor of the Mech & AI Block.", asked)
    assert not guards.misses_where("The library is open until 8 PM.", "when is the library open")
