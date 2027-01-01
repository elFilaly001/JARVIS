"""His name in front of a sentence, as speech-to-text writes it, and what counts as a yes, a no and a goodbye. Words only."""
import re

_NAME = r"(?:jarvis(?:er)?|jarvus|jarvas|javis|jervis|jarviss|jarves|charvis)\b(?!['’]\w)\W*"  # not "Jarvis's car"
_LITTLE = r"(?:(?:uh|um|oh|ah|so|yo|okay|ok|alright|hey|hay|hi|hello|a)\W+){0,2}"
_FRONT = re.compile(rf"^\W*{_LITTLE}{_NAME}", re.I)
_ANYWHERE = re.compile(_NAME, re.I)
_NEAR = re.compile(rf"^\W*(?:[\w']+\W+)?\W*{_LITTLE}{_NAME}", re.I)  # a weak sign begins a second before the name: one other word may stand there
_HEY = re.compile(r"^\W*(?:hey|hay|hi|okay)\W+(?:travis|service|jarbis|jarvi)\b\W*", re.I)
_ALMOST = re.compile(r"^\W*(?:hey\W+)?(?:java(?:\s?script)?|jorgis|jarvitz|jarval)\b\s*[,.!]+\s*(?=\w)", re.I)  # "JavaScript, open Chrome": with the pause it is his name, without it the subject
_ORDER = re.compile(r"^(?:please\s+)?(?:open|close|start|run|play|stop|skip|pause|resume|switch|go|search|turn|set|show|what|how|make|restart|update|learn)\b", re.I)

YES = re.compile(r"\b(?:yes|yeah|yep|yup|sure|ok|okay|confirm|affirmative|proceed|go ahead|go for it|do it|please do|absolutely|correct|i said yes)\b|^\W*please\W*$", re.I)
NOD = re.compile(r"^\W*(?:m+\s?-?h?m+|uh?-?\s?huh|a-?ha)\b\W*$", re.I)
NO = re.compile(r"\b(?:no|nope|nah|don'?t|do not|cancel|stop|negative|never ?mind|not now|leave it)\b|^\W*uh-?\s?uh\b", re.I)
BUT = re.compile(r"\b(?:but|only|just the|without|instead|also|not the|rather|make it|change|call it|with)\b", re.I)
BYE = re.compile(r"^\W*(?:(?:ok|okay|alright|great|cool|good|perfect|nice)\W+)?(?:that'?s all|that will be all|that is all|thanks?|thank you|dismissed?|you can go|goodbye|bye|nothing else|i'?m done|stand down|cheers)\b"
                 r"(?:\W+(?:sir|jarvis|very\s+much|so\s+much|a\s+lot|for\s+(?:your|the)\s+help|that'?s\s+all|for\s+now|bye))*\W*$", re.I)
WHOLE = re.compile(r"^\W*(?:(?:please|jarvis|can you|could you)\W+)*(?:skip(?: this| again)?(?: (?:song|music|track))?|next (?:song|track|tab)|previous (?:song|tab)|pause(?: the)? music|(?:resume|play)(?: the)? music|volume (?:up|down)|louder|quieter|mute|unmute|"
                   r"lock the (?:screen|computer)|what time is it|stop talking|go to sleep|restart yourself|close (?:this|the) tab)(?:\W+(?:please|sir|now))*\W*$", re.I)  # complete orders: no need to wait for more

_FILLER = {"please", "jarvis", "sir", "now", "the", "a", "it", "that", "and", "for", "me", "my", "of", "you", "can"}
_EMPTY = set("shall should shouldn i do does want to s t m d ll really way need not good fine okay ok thanks thank today later yet never all right worries problem mind just is was be nothing anything else one this so uh um oh well no yes man".split())  # adds nothing to a yes or a no
_ORDERS = set("open close start run play stop skip pause resume switch go search turn set show make restart update learn add remove delete build create change install click put take".split())
ALL = re.compile(r"^\W*(?:(?:yes|yeah|okay|please)\W+)*(?:both|all|everything)(?: of (?:them|it|that))?(?:\W+(?:please|sir))*\W*$", re.I)  # to two things in one question
NONE = re.compile(r"^\W*(?:neither|none)(?: of (?:them|it|that))?(?:\W+(?:please|sir))*\W*$", re.I)
LEAVES = re.compile(r"\b(?:(?:do not|don['’]?t) (?:really |even )?(?:know|care|mind)|no idea|not sure|no clue|you (?:can |may |should )?(?:choose|pick|decide|tell me)|your (?:choice|call)|surprise me|whatever|up to you|(?:does not|doesn['’]?t) matter|any of (?:them|those|these)|anything)\b", re.I)
_LEFT = set("i am m ve have is it s what which one of them that honestly really just still yet exactly looking for want to learn know don t or and then so well uh um hm the best first thing me you yourself myself sure not no idea clue sir jarvis please anything whatever".split())  # adds nothing to "I don't know"
_PRAISE = r"(?:(?:that|it|this|she|he|everything|all)(?:['’]?s| is| was| looks)? )?(?:(?:so|very|really|pretty|all) )?(?:good|great|nice|cool|perfect|fine|awesome|amazing|excellent)|(?:good|nice|great) (?:job|work|one)|well done"  # "She's good." was "that's good"
NOTHING = re.compile(rf"^\W*(?:(?:{_PRAISE}|uh+|um+|uhm|hm+|er+|ah+|oh+|so|well|okay|ok|alright|all right|right|i see)\b\W*){{1,3}}$", re.I)  # said to himself, or only "I heard you": nothing to do and nothing to answer


def plain(text, question=""):
    """"yes" or "no" when the sentence is nothing else ("Yes, please."), else "": "okay, skip this" is a new order."""
    if _no(text, question) or NONE.match(text):
        return "no" if answer(text, question) == "no" else ""
    if question and answer(text, question) == "yes":
        return "yes"
    alone = set(re.findall(r"\w+", YES.sub(" ", text).lower())) <= _FILLER | {"thanks", "thank"}
    return "yes" if YES.search(text) and alone or NOD.match(text) or ALL.match(text) else ""


def leaves(text):
    """Does he leave the choice to Jarvis? "I don't know", "you choose", "I don't know what I'm looking for". Not "I don't know, something with code": that is an answer."""
    return bool(LEAVES.search(text)) and set(re.findall(r"[a-z]+", LEAVES.sub(" ", text).lower())) <= _LEFT


def after(text, near=False):
    """What follows his name, None when it isn't there. near = only when it stands near the beginning."""
    m = (_NEAR if near else _ANYWHERE).search(text or "")
    return text[m.end():].strip() if m else None


def almost(text):
    """"Java, skip this music": what follows, when an order does; else None."""
    m = _ALMOST.match(text or "")
    rest = text[m.end():].strip() if m else ""
    return rest if _ORDER.match(rest) else None


def without(text):
    """What was said, without his name in front."""
    text = _HEY.sub("", _FRONT.sub("", text or "")).strip()
    rest = almost(text)
    return text if rest is None else rest


def _parts(question):
    """The words that only one half of a question has: "Should I start Docker, then study Tailwind" -> [{docker, start}, {tailwind, study}]."""
    parts = [set(re.findall(r"\w+", p)) - _FILLER - _EMPTY for p in re.split(r", then | and ", question.lower())]
    return [p - set().union(*(o for o in parts if o is not p)) for p in parts] if len(parts) > 1 else []


def _no(text, question=""):
    """"Yes, stop it" is no no when he was asked whether to stop something."""
    return NO.search(re.sub(r"\bstop\b", "", text, flags=re.I) if YES.search(text) and re.search(r"\bstop\b", question, re.I) else text)


def answer(text, question=""):
    """An answer to a question of his: "yes", "nod", "no", "else" (something new was said, or only a part is wanted) or "" (can't tell)."""
    said, no = re.findall(r"\w+", text.lower()), _no(text, question)
    if NOD.match(text):
        return "nod"
    if ALL.match(text):
        return "yes"
    more = [w for w in re.findall(r"\w+", NO.sub(" ", text).lower()) if w not in _FILLER | _EMPTY]
    if BYE.match(text) or NONE.match(text) or (no or "not" in said) and not more:
        return "no"  # "no, Chrome" is more than a no
    if no:
        return "else"
    asked = set(re.findall(r"\w+", question.lower()))
    halves = [bool(p & set(said)) for p in _parts(question)]
    half = any(halves) and not all(halves)
    if YES.search(text):
        twice = len(YES.findall(text)) > 1 and "but" not in said  # "Yes, also a yes." is one to two questions
        new = [w for w in re.findall(r"\w+", YES.sub(" ", text).lower()) if w not in _FILLER | _EMPTY | asked | ({"also"} if twice else set())]
        if not half and not new and (not BUT.search(text) or twice):
            return "yes"  # "yes, start the back end and the front end of Taxi" only repeats the question
        if half or BUT.search(text) or question and (len(new) > 1 or set(new) & _ORDERS) or len(said) > 6:
            return "else"  # "yes, open Steam" was a yes to everything before 28 December
        return "yes"
    return "else" if len(said) >= 3 or question and (BUT.search(text) or set(more) & (asked | _ORDERS)) else ""
