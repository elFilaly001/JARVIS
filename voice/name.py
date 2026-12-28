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
_PRAISE = r"(?:(?:that|it|this|she|he|everything|all)(?:['’]?s| is| was| looks)? )?(?:(?:so|very|really|pretty|all) )?(?:good|great|nice|cool|perfect|fine|awesome|amazing|excellent)|(?:good|nice|great) (?:job|work|one)|well done"  # "She's good." was "that's good"
NOTHING = re.compile(rf"^\W*(?:(?:{_PRAISE}|uh+|um+|uhm|hm+|er+|ah+|oh+|so|well|okay|ok|alright|all right|right|i see)\b\W*){{1,3}}$", re.I)  # said to himself, or only "I heard you": nothing to do and nothing to answer


def plain(text):
    """"yes" or "no" when the sentence is nothing else ("Yes, please."), else "": "okay, skip this" is a new order."""
    for rx, kind in ((NO, "no"), (YES, "yes")):
        if rx.search(text) and set(re.findall(r"\w+", rx.sub(" ", text).lower())) <= _FILLER | {"thanks", "thank", "yes"} - ({"yes"} if kind == "no" else set()):
            return kind
    return "yes" if NOD.match(text) else ""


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


def answer(text, question=""):
    """An answer to a question of his: "yes", "nod", "no", "else" (something new was said) or "" (can't tell)."""
    said = re.findall(r"\w+", text.lower())
    words = len(said)
    if question and YES.match(text) and not NO.search(text) and set(said) - _FILLER <= {*re.findall(r"\w+", question.lower()), *YES.match(text)[0].lower().split()}:
        return "yes"  # "yes, start the back end and the front end of Taxi": it only repeats the question
    if len(YES.findall(text)) > 1 and not NO.search(text) and set(re.findall(r"\w+", YES.sub("", text).lower())) <= _FILLER | {"also"}:
        return "yes"  # "Yes, also a yes.": to two questions in one
    if NOD.match(text):
        return "nod"
    if YES.search(text) and not NO.search(text) and (words <= 6 and not BUT.search(text)):
        return "yes"
    if BYE.match(text) or NO.search(text) and len(re.findall(r"\w+", re.sub(r"\b(?:please|thanks|thank you|sir|jarvis|now|it|that)\b", "", NO.sub("", text), flags=re.I))) <= 1:
        return "no"  # "no, only the front end" is more than a no
    if words >= 3:
        return "else"
    return "yes" if YES.search(text) else ""
