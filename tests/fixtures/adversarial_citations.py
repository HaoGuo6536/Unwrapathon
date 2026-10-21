"""Deterministic app reviews and the complete PLAN-007 E4 citation set."""

from uuid import NAMESPACE_URL, uuid5

from unwrapathon.contracts import Citation, FailureReason

A1, A2, A3, A4, B1, UNKNOWN = (
    str(uuid5(NAMESPACE_URL, f"unwrapathon:verifier:{name}"))
    for name in ("a1", "a2", "a3", "a4", "b1", "unknown")
)
RAW_TEXTS = {
    A1: (
        "The latest update keeps signing me out of the app. "
        "I can’t open my saved playlists anymore. "
        "The app keeps logging out. Please fix the login screen."
    ),
    A2: (
        "My downloaded songs disappear after every restart.\n"
        "I can't listen to my music on the train. "
        "The offline  player takes forever to load."
    ),
    A3: (
        "The café playlist refuses to load on mobile data. "
        "The player says “try again later” every morning. "
        "Saving\u00a0my favorite albums takes far too long."
    ),
    A4: "The résumé of my listening history vanished after the update.",
    B1: (
        "The subscription price doubled without any warning. "
        "I paid for a full year and still see ads."
    ),
}
MEMBER_RECORD_IDS = (A1, A2, A3, A4)
EXACT = Citation(record_id=A1, quote="The latest update keeps signing me out of the app.")
BOUNDARY_QUOTE = "The app keeps logging out"

BAD_CASES = [
    ("paraphrase", Citation(record_id=A1, quote="The new version repeatedly logs me out."),
     FailureReason.QUOTE_NOT_VERBATIM),
    ("one_word_dropped", Citation(record_id=A1,
                                quote="The latest update signing me out of the app."),
     FailureReason.QUOTE_NOT_VERBATIM),
    ("case_changed", Citation(record_id=A1, quote=EXACT.quote.lower()),
     FailureReason.QUOTE_NOT_VERBATIM),
    ("ellipsis_elision", Citation(record_id=A1,
                                quote="The latest update...signing me out of the app."),
     FailureReason.QUOTE_NOT_VERBATIM),
    ("other_theme_correct_id", Citation(record_id=B1, quote=RAW_TEXTS[B1]),
     FailureReason.ID_NOT_IN_THEME),
    ("other_theme_wrong_id", Citation(record_id=A1, quote=RAW_TEXTS[B1]),
     FailureReason.QUOTE_NOT_VERBATIM),
    ("spans_two_records", Citation(record_id=A1,
                                 quote="Please fix the login screen. "
                                       "My downloaded songs disappear after every restart."),
     FailureReason.QUOTE_NOT_VERBATIM),
    ("fabricated_uuid", Citation(record_id=UNKNOWN, quote=EXACT.quote),
     FailureReason.ID_UNKNOWN),
    ("malformed_id", Citation(record_id="rec-123", quote=EXACT.quote),
     FailureReason.ID_UNKNOWN),
    ("24_characters", Citation(record_id=A1, quote=BOUNDARY_QUOTE[:24]),
     FailureReason.QUOTE_TOO_SHORT),
]
GOOD_CASES = [
    ("exact", EXACT),
    ("newline_to_space", Citation(record_id=A2,
                                 quote="restart. I can't listen to my music on the train.")),
    ("doubled_spaces", Citation(record_id=A2,
                               quote="The offline player takes forever to load.")),
    ("doubled_spaces_in_quote", Citation(record_id=A1,
                                        quote=EXACT.quote.replace(" ", "  "))),
    ("curly_to_straight_apostrophe", Citation(record_id=A1,
                                           quote="I can't open my saved playlists anymore.")),
    ("straight_to_curly_apostrophe", Citation(record_id=A2,
                                           quote="I can’t listen to my music on the train.")),
    ("decomposed_to_composed", Citation(record_id=A3,
                                      quote="The cafe\u0301 playlist refuses to load on mobile data.")),
    ("composed_to_decomposed", Citation(record_id=A4,
                                      quote="The résumé of my listening history vanished")),
    ("curly_double_quotes", Citation(record_id=A3,
                                    quote='The player says "try again later" every morning.')),
    ("nonbreaking_space", Citation(record_id=A3,
                                  quote="Saving my favorite albums takes far too long.")),
    ("25_characters", Citation(record_id=A1, quote=BOUNDARY_QUOTE)),
]
