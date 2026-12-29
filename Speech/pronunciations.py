"""How the goonj voice says names it would otherwise get wrong.

Each entry: (pattern on the spoken text, sounds, speed). The sounds are
Kokoro/misaki phonemes and were picked against a team member's own
recordings, then checked by ear (29 December 2026). Recordings are not in git.

"A I" are capital letters here because that is how this model writes the
sounds in "day" and "eye". Speed is per name: Mattoor and Advaiya grew an
extra sound when said more slowly.
"""

NAMES = [
    (r"\bAdi\s+Sh?ankara\b", "ˈaːdʰɪ ʃˈʌŋkəɾˌaː", 0.9),
    (r"\bASIET\b", "ˌA ˌɛs ˌI ˌiː tˈiː", 0.9),            # spelled out
    (r"\bSringeri\b", "sɾˈɪŋɡeːɾi", 0.9),
    (r"\bKalady\b", "kˈaːləɖˌi", 0.9),                      # hard d, not "dh"
    (r"\bMattoor\b", "mˈʌttˈuːr", 1.1),
    (r"\bVidh?ya\s+Bharath?i\s+Nagar\b", "vˈɪdʰjɑː bˈɑːɾəði nˈʌɡəɾ", 0.9),
    (r"\bBrahma\b", "bɾˈɛmmɑː", 0.9),
    (r"\bAshwamedha\b", "ˌaːʃwəmˈeːdʰa", 0.9),
    (r"\bPrayag\b", "pɹˈAɑːɡ", 0.9),
    (r"\bAdvaiya\b", "ədʰwˈIjaː", 1.1),
    (r"\bTinker\s?Hub\b", "tˈɪŋkəɹ hˈʌb", 0.9),
]
