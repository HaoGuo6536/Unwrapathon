"""Seeded E2 fixtures: eight app-review topics and genuinely unrelated noise."""

import numpy as np

TOPICS = (
    "login", "advertisements", "offline downloads", "subscription price",
    "shuffle", "podcasts", "crashes", "audio quality",
)
TEMPLATES = (
    (
        "My password is accepted but the login screen sends me back to sign in {slot}.",
        "I keep getting logged out of my account and must enter my password again {slot}.",
        "The sign-in verification code never arrives, so I cannot log into my account {slot}.",
        "Please fix account authentication; signing in loops back to the password prompt {slot}.",
        "Resetting my password still leaves me locked out at the login page {slot}.",
    ),
    (
        "The advertisements interrupt every second song with another commercial {slot}.",
        "I hear more advertising than music; these repeated ads are unbearable {slot}.",
        "Please reduce the number of commercials between tracks; there are too many ads {slot}.",
        "The same loud advertisement repeats endlessly during every ad break {slot}.",
        "Unskippable advertising breaks keep interrupting my listening with commercials {slot}.",
    ),
    (
        "Downloaded songs disappear from offline storage whenever I lose internet {slot}.",
        "Offline downloads refuse to play in airplane mode despite being saved {slot}.",
        "I saved albums for offline listening but the downloads require an internet connection {slot}.",
        "The download button never finishes saving songs for use without wifi {slot}.",
        "Please fix offline mode; my downloaded music is unavailable without mobile data {slot}.",
    ),
    (
        "The monthly subscription price has increased again and is too expensive {slot}.",
        "Premium membership costs too much; please offer a cheaper subscription plan {slot}.",
        "The family subscription bill doubled, making the monthly fee unaffordable {slot}.",
        "I cannot justify this subscription price increase; the membership fee is excessive {slot}.",
        "Please lower premium pricing because the annual subscription costs a fortune {slot}.",
    ),
    (
        "Shuffle keeps repeating the same few songs instead of randomizing my playlist {slot}.",
        "My playlist shuffle order is never random; the same tracks always come first {slot}.",
        "Please fix shuffle randomness so every song in my playlist gets a turn {slot}.",
        "Shuffling a large playlist only picks a tiny handful of tracks on repeat {slot}.",
        "The shuffle algorithm ignores most songs and repeats a predictable playlist sequence {slot}.",
    ),
    (
        "Podcast episodes resume at the wrong timestamp and lose my listening progress {slot}.",
        "The podcast player skips whole episodes instead of continuing where I stopped {slot}.",
        "Please remember my podcast playback position; long episodes always restart {slot}.",
        "Podcast playback speed resets and the episode progress marker is incorrect {slot}.",
        "My subscribed podcasts show episodes as unplayed after I finish listening {slot}.",
    ),
    (
        "The app crashes immediately on launch and closes to the home screen {slot}.",
        "Opening this app causes a fatal crash; it shuts down before I can do anything {slot}.",
        "Please fix the startup crash because the application force closes every time {slot}.",
        "The application freezes on its splash screen then crashes back to the desktop {slot}.",
        "Since the update the app keeps crashing and unexpectedly terminating {slot}.",
    ),
    (
        "Sound quality is terrible; the audio is distorted with crackling and hiss {slot}.",
        "Even at the highest bitrate the music sounds muffled and compressed {slot}.",
        "Please improve audio fidelity; I hear distortion rather than clear sound {slot}.",
        "The bass sounds muddy and the treble crackles because of poor audio quality {slot}.",
        "High quality streaming still produces thin, tinny sound with audible compression {slot}.",
    ),
)


def noise_sentences(rng: np.random.Generator) -> list[str]:
    """Pre-registered: 40 unrelated frames x 5 variants, plus 200 word salads.

    [assumed] Half coherent off-topic text, half shuffled vocabulary. These are
    deliberately not all one sentence frame, and none uses a planted topic slot.
    Off-topic sentences may form legitimate clusters; measure rather than hide it.
    """
    frames = (
        ("Roast the {x} until tender, then sprinkle with cumin.",
         "carrots potatoes parsnips peppers aubergines"),
        ("A {x} nested among the reeds beside the pond.", "heron swan duck stork crane"),
        ("The expedition mapped {x} beneath the limestone ridge.",
         "caverns tunnels sinkholes fissures chambers"),
        ("Fold the {x} diagonally to make an origami bird.", "paper napkin foil parchment sheet"),
        ("My seedlings need more {x} before they can flower.", "water sunlight nitrogen mulch compost"),
        ("The telescope revealed {x} beyond the constellation.",
         "nebulae galaxies comets planets asteroids"),
        ("Our goalkeeper blocked the {x} during extra time.", "penalty header volley shot rebound"),
        ("Archaeologists uncovered {x} in the ancient tomb.", "coins beads pottery jewelry carvings"),
        ("Mix {x} into the dough and leave it to rise.", "yeast flour salt butter honey"),
        ("The fabric was dyed {x} before weaving began.", "indigo crimson violet turquoise ochre"),
        ("A cold front will bring {x} to the northern valley.", "snow hail sleet fog frost"),
        ("Please tighten the {x} beneath the leaking sink.", "nut washer joint fitting valve"),
        ("The museum exhibit explains how {x} evolved.", "whales horses turtles insects ferns"),
        ("Our hiking route crosses a {x} near the summit.", "glacier meadow gorge stream plateau"),
        ("The dentist examined my {x} during the checkup.", "molars gums incisors enamel bite"),
        ("A treaty established {x} between the neighboring kingdoms.",
         "peace borders trade cooperation neutrality"),
        ("The laboratory detected {x} in the mineral specimen.", "copper sulfur iron quartz mica"),
        ("She knitted a {x} from the leftover wool.", "scarf mitten sweater hat blanket"),
        ("The chess lesson covered {x} in the endgame.", "pawns rooks bishops knights opposition"),
        ("A ferry carried {x} across the harbor before dawn.", "trucks passengers cargo bicycles cattle"),
        ("The horse cleared the {x} without hesitation.", "fence ditch hurdle gate barrier"),
        ("We measured the triangle's {x} in geometry class.", "area perimeter altitude base angle"),
        ("The beekeeper inspected the {x} inside the hive.", "queen larvae honeycomb drones wax"),
        ("Their wedding guests tossed {x} as the couple departed.", "rice petals confetti lavender seeds"),
        ("A potter shaped the {x} on a spinning wheel.", "vase bowl jug urn cup"),
        ("The divers found {x} along the coral reef.", "anemones sponges starfish eels clams"),
        ("Tomorrow's lecture concerns {x} in medieval society.", "agriculture taxation warfare religion law"),
        ("Wash the {x} gently before arranging them in a vase.", "roses lilies tulips daisies dahlias"),
        ("The mechanic replaced the worn {x} on the tractor.", "belt tire axle bearing piston"),
        ("A fox was spotted near the {x} at dusk.", "orchard hedgerow vineyard pasture creek"),
        ("The sculpture was carved from {x} with hand tools.", "marble granite limestone sandstone jade"),
        ("Our geography quiz asked about {x} in South America.", "rivers mountains capitals deserts forests"),
        ("The tailor shortened the {x} for a better fit.", "sleeves trousers skirt cuffs hem"),
        ("A sourdough starter smells of {x} after fermentation.", "apples vinegar yogurt malt fruit"),
        ("The gymnast practiced a {x} on the balance beam.", "leap turn handstand cartwheel dismount"),
        ("Fresh {x} appeared along the woodland trail.", "footprints mushrooms berries acorns blossoms"),
        ("The courtroom heard testimony from the {x}.", "witness detective accountant landlord defendant"),
        ("The farmer planted {x} before the spring rains.", "barley wheat oats rye millet"),
        ("A balloon drifted over the {x} during the festival.", "castle cathedral plaza bridge stadium"),
        ("Her watercolor painting depicts a {x} in winter.", "cottage village mill barn lighthouse"),
    )
    coherent = [frame.format(x=word) for frame, words in frames for word in words.split()]
    vocabulary = sorted({word for _, words in frames for word in words.split()})
    shuffled = set()
    while len(shuffled) < 200:
        words = rng.choice(vocabulary, size=int(rng.integers(8, 25)), replace=False)
        shuffled.add(" ".join(words) + ".")
    return coherent + sorted(shuffled)


def make_corpus(seed: int = 42) -> tuple[list[str], np.ndarray]:
    """200 unique sentences per topic plus 400 mixed-vocabulary noise sentences.

    [assumed] Noise is 20% of the total, not 20% added to the topic count.
    Shared device/time slots avoid leaking topic identity through irrelevant slots.
    """
    rng = np.random.default_rng(seed)
    devices = ("on my phone", "on my tablet", "on my laptop", "on my desktop")
    times = (
        "today", "this morning", "this evening", "yesterday", "this week",
        "since Monday", "over the weekend", "after lunch", "before work", "at night",
    )
    texts, labels = [], []
    for topic, templates in enumerate(TEMPLATES):
        for template in templates:
            for device in devices:
                for time in times:
                    texts.append(template.format(slot=f"{device} {time}"))
                    labels.append(topic)
    texts.extend(noise_sentences(rng))
    labels.extend([-1] * 400)
    order = rng.permutation(len(texts))
    return [texts[i] for i in order], np.asarray(labels, dtype=np.int64)[order]


def make_blobs(seed: int = 42, n: int = 2000) -> tuple[np.ndarray, np.ndarray]:
    """[assumed] Isotropic Gaussian perturbations of eight unit directions; 20% noise."""
    if n < 10 or n % 10:
        raise ValueError("n must be a positive multiple of ten")
    rng = np.random.default_rng(seed)
    centers = rng.normal(size=(8, 384))
    centers /= np.linalg.norm(centers, axis=1, keepdims=True)
    labels = np.repeat(np.arange(8), n // 10)
    emb = centers[labels] + rng.normal(scale=0.025, size=(len(labels), 384))
    emb = np.vstack((emb, rng.normal(size=(n // 5, 384))))
    emb = (emb / np.linalg.norm(emb, axis=1, keepdims=True)).astype(np.float32)
    labels = np.concatenate((labels, np.full(n // 5, -1)))
    order = rng.permutation(n)
    return emb[order], labels[order]
