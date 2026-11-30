"""Turn plain English editing instructions into bounded, local clip decisions."""

import re
from dataclasses import dataclass

MAX_PROMPT = 500
_NUMBERS = dict(
    zip(["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"], range(11))
)
_LENGTH = r"\b(\d+)[\s-]*(?:seconds?|secs?|s)\b"
_COUNT = (
    r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|zero|a|an|single)\s+"
    r"(?:\d+[\s-]*(?:seconds?|secs?|s)[\s-]+)?(?:shorts?|clips?)\b"
)
_NO_CAPTIONS = (
    r"\b(?:no|without|remove|disable|turn off|skip|don.t add)\s+(?:auto[- ]?)?(?:captions?|subtitles?)\b"
    r"|\b(?:captions?|subtitles?)\s+off\b"
)
_CAPTIONS = r"\b(?:captions?|subtitles?)\b"
_CROP = r"\b(?:cent(?:er|re)[ -]crop(?:ped)?|crop|fill (?:the )?(?:vertical )?frame)\b"
_FIT = (
    r"\b(?:fit|blurred background|keep (?:the )?(?:whole|full|entire) (?:picture|frame|video)"
    r"|(?:no|without|don.t|do not)\s+(?:cent(?:er|re)[ -])?crop(?:ping)?)\b"
)
_QUALITY = r"\b(720|1080)p\b"
_CLOCK = r"\d{1,4}:\d{2}(?::\d{2})?"
_RANGE = rf"(?<![\d:])({_CLOCK})\s*(?:to|through|[-–—])\s*({_CLOCK})(?![\d:])"
_HOOK = r"\b(?:strong (?:openings?|hooks?)|(?:start|open) with (?:a )?(?:hook|question))\b"
_FOCUS = r"\b(?:about(?!\s+\d)|focus(?:ed)? on|talk(?:s|ing)? about|discuss(?:es|ing)?|mention(?:s|ing)?)\s+"
_AVOID = r"\b(?:avoid|exclude|skip|leave out|don.t include)\s+(?!\s*(?:captions?|subtitles?)\b)"
_TOPIC = re.compile(
    rf"(?P<avoid>{_AVOID})|(?P<focus>{_FOCUS})",
    re.IGNORECASE,
)
_TOPIC_END = re.compile(
    rf"[,;.\n!?]|\s+(?:and|but|with|without|in|at)\s+(?=(?:(?:add|use|keep|no|make|include)\s+)?"
    rf"(?:{_NO_CAPTIONS}|{_CAPTIONS}|{_FIT}|{_CROP}|{_COUNT}|{_LENGTH}|{_QUALITY}|{_HOOK}|{_RANGE}|{_TOPIC.pattern}))",
    re.IGNORECASE,
)
_STOP = {
    "a",
    "an",
    "the",
    "of",
    "and",
    "or",
    "on",
    "for",
    "with",
    "in",
    "to",
    "is",
    "was",
    "this",
    "that",
    "at",
    "me",
    "it",
    "i",
    "you",
    "he",
    "she",
    "we",
    "they",
    "about",
}


@dataclass(frozen=True)
class Direction:
    focus: str = ""
    avoid: str = ""
    window: tuple[int, int] | None = None
    hook: bool = False


def _seconds(timestamp: str) -> int:
    parts = [int(value) for value in timestamp.split(":")]
    if any(part >= 60 for part in parts[1:]):
        raise ValueError("Use timestamps like 0:12 to 0:35.")
    return sum(value * 60**index for index, value in enumerate(reversed(parts)))


def interpret(prompt: str) -> tuple[dict, Direction]:
    """Extract supported settings and keep topic text separate from editing commands."""
    if not prompt.strip():
        return {}, Direction()
    commands = prompt.casefold()
    topics = {}
    offset = 0
    while match := _TOPIC.search(commands, offset):
        # Quoting a topic preserves punctuation and words that look like settings.
        remaining = commands[match.end() :]
        quoted = re.match(r'["“]([^"”]+)["”]', remaining)
        boundary = _TOPIC_END.search(remaining) if not quoted else None
        end = quoted.end() if quoted else boundary.start() if boundary else len(remaining)
        topic = quoted[1] if quoted else remaining[:end].strip(" \"'“”")
        if not terms(topic):
            raise ValueError("Include a topic to focus on or a phrase to leave out.")
        topics[match.lastgroup] = topic
        commands = commands[: match.start()] + " " + remaining[end:]
        offset = match.start() + 1

    settings = {}
    if match := re.search(_COUNT, commands):
        number = match[1]
        count = int(number) if number.isdecimal() else _NUMBERS.get(number, 1)
        if not 1 <= count <= 5:
            raise ValueError("Ask for between 1 and 5 clips.")
        settings["count"] = count
    if match := re.search(_LENGTH, commands):
        length = int(match[1])
        settings["length"] = length
    if re.search(_NO_CAPTIONS, commands):
        settings["captions"] = False
    elif re.search(_CAPTIONS, commands):
        settings["captions"] = True
    if re.search(_FIT, commands):
        settings["framing"] = "fit"
    elif re.search(_CROP, commands):
        settings["framing"] = "crop"
    if match := re.search(_QUALITY, commands):
        settings["resolution"] = int(match[1])

    window = None
    if match := re.search(_RANGE, commands):
        start, end = map(_seconds, match.groups())
        if not 0 < end - start <= 60:
            raise ValueError("Give a timestamp range that ends after it starts and lasts at most 60 seconds.")
        if settings.get("count", 1) != 1 or settings.get("length", end - start) != end - start:
            raise ValueError(
                "An exact timestamp range makes one clip. Remove the conflicting count or length."
            )
        window = start, end
        settings.update(count=1, length=end - start)
    elif not 15 <= settings.get("length", 30) <= 60:
        raise ValueError("Ask for 15 to 60 seconds per clip, or give an exact timestamp range.")

    direction = Direction(**topics, window=window, hook=bool(re.search(_HOOK, commands)))
    if not settings and direction == Direction():
        raise ValueError(
            "Try asking for a topic, an exact time range, strong openings, "
            "or settings such as two 20-second clips with captions."
        )
    return settings, direction


def terms(text: str) -> tuple[str, ...]:
    def normalize(word):
        if len(word) > 4 and word.endswith("ies"):
            return word[:-3] + "y"
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            return word[:-1]
        return word

    return tuple(normalize(word) for word in re.findall(r"[^\W_]+", text.casefold()) if word not in _STOP)
