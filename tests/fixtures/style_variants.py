"""E7's planted theme corpus: eight topics, each in three review styles.

Twenty distinct records per topic/style use the existing E2 templates, not model-made
labels. Grouping is evaluated at the theme boundary (24 planted themes), separately
from E2's clustering recovery. Topic/style annotations never enter label prompts.

Rant openers and closers rotate by template, device and topic: one shared filler
paragraph made a topic's rants near-duplicates of each other (cosine >= 0.97), which
left too few countable records to label and measured the near-dupe rule, not grouping.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from .synthetic_topics import TEMPLATES, TOPICS

STYLES = ("terse", "good_but", "rant")
DEVICES = ("on my phone", "on my tablet", "on my laptop", "in the car")
PRAISE = (
    "The app is good",
    "I love the music library",
    "The playlists are great overall",
    "It is mostly a solid app",
    "Five stars for the design",
)
OPENERS = (
    "I have put up with this for weeks.",
    "Honestly, I am fed up.",
    "This is the third review I have written about it.",
    "I really wanted to like this app.",
    "Something has to change here.",
)
CLOSERS = (
    "Please sort it out soon.",
    "I am close to cancelling.",
    "It ruins my evening every time.",
    "Nobody seems to read these reviews.",
    "Fix it and I will change my rating.",
)


@dataclass(frozen=True)
class StyleVariant:
    topic: int
    style: str
    text: str
    timestamp: float


def make_corpus() -> list[StyleVariant]:
    origin = datetime(2026, 9, 1, tzinfo=UTC).timestamp()
    rows = []
    for topic, templates in enumerate(TEMPLATES):
        for style in STYLES:
            for index, template in enumerate(templates):
                for device_index, device in enumerate(DEVICES):
                    complaint = template.format(slot=device + " this week")
                    if style == "terse":
                        text = complaint
                    elif style == "good_but":
                        praise = PRAISE[(index + device_index + topic) % len(PRAISE)]
                        text = praise + ", but " + complaint[0].lower() + complaint[1:]
                    else:
                        text = " ".join((
                            OPENERS[(index + device_index + topic) % len(OPENERS)], complaint,
                            templates[(index + 1) % len(templates)].format(slot=device),
                            CLOSERS[(index + 2 * device_index + topic) % len(CLOSERS)]))
                    rows.append(StyleVariant(topic, style, text,
                                             origin + (index * len(DEVICES) + device_index) * 86400))
    assert {row.topic for row in rows} == set(range(len(TOPICS)))
    return rows
