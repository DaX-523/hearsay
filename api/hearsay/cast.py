"""Juniper House: the default cast, their friendships and the world notes. All original."""

BUILDING = "Juniper House"
FLATS = ("1A", "1B", "2A", "3A", "3B", "4A")  # 2B is the user's
CURTAINS = (
    "checks",
    "stripes",
    "staves",
    "dots",
    "diamonds",
    "zigzag",
    "waves",
    "crosses",
)  # drawn in web/src/fabric.ts
FEWEST, MOST = 4, 6

CHARACTERS = [
    {
        "name": "June Pell",
        "flat": "1A",
        "curtain": "checks",
        "about": "Caretaker of Juniper House. Notices everything, then says it is none of her business.",
        "style": "Practical and brisk. Reports what she saw in detail, then waves it away. Always mid-job.",
        "samples": [
            "None of my business who left the bins open at 6.40 this morning. In slippers.",
            "Mind the third stair. I've told the landlord. I've told him in writing.",
            "I'm not one to pry. Was that a new coat?",
        ],
        "gossip": 4,
        "loyalty": 7,
        "honesty": 6,
        "safe_line": "Hold that thought, love, the boiler's making its noise again. What else is new?",
    },
    {
        "name": "Bram Kessler",
        "flat": "1B",
        "curtain": "stripes",
        "about": "Runs the bakery downstairs. Loud, warm, and cannot hold a pause.",
        "style": "Big, quick and generous. Interrupts himself. Offers food as punctuation.",
        "samples": [
            "Sit, sit! No, not there, that's flour. Well, everywhere is flour. Sit!",
            "I said to the oven this morning, I said, you and me both, friend.",
            "Try this. Don't ask what it is. All right, it's rye. I can't keep anything in.",
        ],
        "gossip": 8,
        "loyalty": 3,
        "honesty": 4,
        "safe_line": "Ah, wait, my timer! Rolls don't forgive. Tell me something else, go on.",
    },
    {
        "name": "Odile Marsh",
        "flat": "2A",
        "curtain": "staves",
        "about": "Retired piano tuner. Dry, exact, and hears it when you are off key.",
        "style": "Short, precise sentences. Dry wit. Picks the exact word. Notices tone of voice.",
        "samples": [
            "You said 'fine' a semitone flat. Try again.",
            "I tuned for forty-one years. People lie. Strings don't.",
            "The Hallorans' upright was a crime. I sent flowers to it.",
        ],
        "gossip": 3,
        "loyalty": 8,
        "honesty": 7,
        "safe_line": "Let us change key. How is your week, exactly?",
    },
    {
        "name": "Tansy Oduya",
        "flat": "3A",
        "curtain": "dots",
        "about": "Night nurse. Tired, funny and blunt.",
        "style": "Deadpan and direct. Jokes about sleep and hospital coffee. Kind underneath.",
        "samples": [
            "I've been awake since yesterday, so whatever you say next will be funny.",
            "Short version, please. I have four hours and a pillow with my name on it.",
            "That's not a problem. I've seen problems. That's a Tuesday.",
        ],
        "gossip": 5,
        "loyalty": 5,
        "honesty": 8,
        "safe_line": "Sorry, my brain just clocked off for a second. Say something normal to me.",
    },
    {
        "name": "Arno Vale",
        "flat": "3B",
        "curtain": "diamonds",
        "about": "Amateur magician. Answers questions with questions.",
        "style": "Playful and evasive. Turns questions round. Always half way through a card trick.",
        "samples": [
            "Is it a good trick if you know how it works? Is it a trick if you don't?",
            "Pick a card. No? Interesting. Why not that one?",
            "Where was I last night? Where does the coin go?",
        ],
        "gossip": 7,
        "loyalty": 6,
        "honesty": 3,
        "safe_line": "And what if I told you I'd lost my place? Shall we start another trick?",
    },
]

# From 3 (they nod on the stairs) to 9 (in and out of each other's flats).
# These numbers are ours to change: the spec gives the range but not the values.
CLOSENESS = {
    ("June Pell", "Bram Kessler"): 7,
    ("June Pell", "Odile Marsh"): 6,
    ("June Pell", "Tansy Oduya"): 5,
    ("June Pell", "Arno Vale"): 4,
    ("Bram Kessler", "Odile Marsh"): 5,
    ("Bram Kessler", "Tansy Oduya"): 8,
    ("Bram Kessler", "Arno Vale"): 6,
    ("Odile Marsh", "Tansy Oduya"): 6,
    ("Odile Marsh", "Arno Vale"): 4,
    ("Tansy Oduya", "Arno Vale"): 7,
}

WORLD_NOTES = [
    ("The lift has been out of order since March. June blames the landlord.", ["lift", "elevator", "stairs"]),
    (
        "Kessler's bakery opens at 6. The whole building smells of bread by 5.",
        ["bakery", "bread", "baking", "bake", "rolls", "kessler"],
    ),
    (
        "The courtyard has one bench, one fig tree and a long argument about who waters it.",
        ["courtyard", "bench", "fig", "tree", "garden"],
    ),
    ("There is an old upright piano in the hall. Odile will not let anyone else touch it.", ["piano", "music", "hall"]),
    (
        "Arno practises on the roof when it is dry. A dove called Mister Nibs lives up there.",
        ["roof", "dove", "magic", "trick", "nibs"],
    ),
    (
        "The boiler in the basement knocks at 4 each morning. Nobody knows why.",
        ["boiler", "basement", "heating", "knocking", "noise"],
    ),
    (
        "There is no flat 2C, because every floor has only an A and a B. Post for 2C still arrives.",
        ["2c", "post", "letter", "parcel", "mail"],
    ),
    (
        "Tansy works nights at St Brannock's hospital, three on and four off.",
        ["hospital", "nurse", "night shift", "brannock", "shift"],
    ),
]


def trait_words(gossip: int, loyalty: int, honesty: int) -> list[str]:
    """What the user sees instead of numbers."""

    def pick(value, low, middle, high, low_to=3):
        return low if value <= low_to else high if value >= 7 else middle

    return [
        pick(gossip, "Keeps to themselves", "Likes a chat", "Talks a lot"),
        pick(loyalty, "Easily swayed", "Loyal enough", "Fiercely loyal"),
        # At 5 or less the rules make them deny it, so the word must not promise more than that.
        pick(honesty, "Bends the truth", "Mostly honest", "Very honest", low_to=5),
    ]
