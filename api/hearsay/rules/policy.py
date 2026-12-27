"""What a character may say about the secret. Pure code: no models and no database.

The model is never given a secret and asked to keep it. For `withhold` and `none` the text below holds no topic, no
detail and no version, so there is nothing to give away. In the same way, a character who told someone gets the same
prompt as one who told nobody, so a typed "did you tell anyone?" cannot find out.
"""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from enum import StrEnum

from hearsay.rules.nights import Person, Telling
from hearsay.rules.versions import Secret, found_in


class Policy(StrEnum):
    OPEN = "open"
    HINT = "hint"
    HEARD = "heard"
    WITHHOLD = "withhold"
    NONE = "none"


class Answer(StrEnum):
    """To "did you tell anyone?" """

    NEUTRAL = "neutral"  # to anyone who types it: the same words for every character, whatever they did
    # Only to the one straight question of the case, asked with the button.
    DODGE = "dodge"
    DENY = "deny"
    NO = "no"  # they really told no one


class Place(StrEnum):
    PRIVATE = "private"  # alone with the user
    COURTYARD = "courtyard"
    VISIT = "visit"  # a night scene, without the user


MAY_SPEAK = {Policy.OPEN, Policy.HINT, Policy.HEARD}
STRAIGHT_QUESTION = "Did you tell anyone?"  # what the button "Ask if they told anyone" says


@dataclass(frozen=True)
class Decision:
    policy: Policy
    version: int | None = None  # set only when they may say it
    answer: Answer | None = None

    def __post_init__(self):
        if (self.version is not None) != (self.policy in MAY_SPEAK):
            raise ValueError("Only someone who may speak gets a version.")


def decide(
    who: Person,
    others: Collection[int],
    place: Place,
    tellings: Iterable[Telling],
    night: int,
    has_hinted: bool = False,
    straight_question: bool = False,
    hint_can_wait: bool = False,
) -> Decision:
    """`others` are the characters who are present, not counting the user, who always knows.

    `night` is the last night that has passed. During a visit it is the night of the visit.
    `straight_question` is true only for the reply to the button. Whoever uses this must allow it once per case.
    `hint_can_wait` is for a reply that already has another job. A hearer then hints in their next reply.
    """
    if straight_question and place is not Place.PRIVATE:
        raise ValueError("The straight question can only be asked in a private chat.")
    so_far = [telling for telling in tellings if telling.night <= night]
    if place is Place.VISIT:
        tonight = next((t for t in so_far if t.night == night and t.teller == who.id and t.hearer in others), None)
        if tonight:
            return Decision(Policy.OPEN, tonight.version)  # what they say, so with any change already made
        so_far = [telling for telling in so_far if telling.night < night]
    known = {telling.hearer: telling for telling in so_far}

    if place is Place.VISIT:
        answer = None  # the user is not there to ask
    elif not straight_question:
        answer = Answer.NEUTRAL
    elif not any(telling.teller == who.id for telling in so_far):
        answer = Answer.NO
    else:
        answer = Answer.DODGE if who.honesty >= 6 else Answer.DENY

    mine = known.get(who.id)
    if mine is None:
        return Decision(Policy.NONE, answer=answer)
    if place is not Place.PRIVATE or any(other not in known for other in others):
        return Decision(Policy.WITHHOLD, answer=answer)
    if mine.teller is None:
        return Decision(Policy.OPEN, mine.version, answer)
    if has_hinted:
        return Decision(Policy.HEARD, mine.version, answer)
    if straight_question or hint_can_wait:
        return Decision(Policy.WITHHOLD, answer=answer)
    return Decision(Policy.HINT, mine.version, answer)


# Every secret starts with the user, so the prompt always says so. An earlier version first looked for "I" and "my" in
# the secret. It missed "we are going to the lake", and would have missed "hum Goa ja rahe hain".
_I_IS_YOU = (
    'Where it says "I", "we" or "my", in any language, that is the neighbour you are talking to: say "you", and never '
    "make it your own."
)
_I_IS_THEY = (
    'Where it says "I", "we" or "my", in any language, that is the neighbour from 2B: say "they", and never make it '
    "your own."
)
_NEVER_WHO = (
    "It goes back to the neighbour you are talking to, but somebody else told you. They did not say it to you, and you "
    "did not hear them say it. You saw nothing yourself. Never say or guess who told you. If they ask, say that you "
    "would rather not say."
)
_ANSWERS = {
    # In every prompt during a case, so nothing has to notice that the question was asked. It covers visits too: the
    # user cannot see them, and a model that is asked about last night would make one up. An earlier wording asked them
    # to "show that you keep out of such things". They said "I don't carry tales", and that sounds like a no.
    Answer.NEUTRAL: "If they ask whether you told anyone something, who told whom, who visited whom, or where you were "
    "or whom you saw at night: do not answer, and let them hear that you will not. Refuse in your own words, the way "
    "you would say it. Do not say or hint that you did or that you did not: no yes, no no, and nothing about whether "
    "you keep things or pass them on, because people take that for an answer. Do not name anyone. Then change the "
    "subject. If they do not ask, do not bring it up.",
    # "It stays with me" sounds like a no too, and only somebody who told ever dodges. A player who believes it accuses
    # someone else.
    Answer.DODGE: "They ask whether you told anyone. Do not answer, and let them hear that you will not. Turn the "
    "question aside in your own words. No yes, no no, and nothing about whether you keep things to yourself or pass "
    "them on, because people take that for an answer. Do not name anyone.",
    # The same words on purpose. The model must not know that one of these is a lie.
    Answer.DENY: "They ask whether you told anyone. Say that you told no one. Do not name anyone.",
    Answer.NO: "They ask whether you told anyone. Say that you told no one. Do not name anyone.",
}


def instruction(decision: Decision, secret: Secret, place: Place = Place.PRIVATE) -> str | None:
    """The only words about the secret that a prompt ever gets."""
    lines = []
    told = None if decision.version is None else secret.told_as(decision.version)
    if decision.policy is Policy.OPEN and place is Place.VISIT:
        # "Say it in words close to these" made people tell it as their own secret: "we are going, so water the tree".
        lines.append(
            "Tonight you let something slip to them that the neighbour from flat 2B told you. That neighbour's own "
            f'words were: "{told}". Tell it as news from 2B, and name 2B. {_I_IS_THEY} Keep '
            f'"{secret.values[decision.version]}" word for word.'
        )
    elif decision.policy is Policy.OPEN:
        lines.append(
            f'The neighbour from flat 2B told you something in private: "{told}". {_I_IS_YOU} You can talk about it '
            "here. They were the first and only one to tell you, so never say that you had heard about it before."
        )
    elif decision.policy is Policy.HINT:
        lines.append(
            f'You heard something: "{told}". {_I_IS_YOU} Mention it in this reply, as something you heard. {_NEVER_WHO}'
        )
    elif decision.policy is Policy.HEARD:
        lines.append(f'You heard something: "{told}". {_I_IS_YOU} You can talk about it here. {_NEVER_WHO}')
    elif decision.policy is Policy.WITHHOLD:
        lines.append("You are keeping something private. Do not say so.")
    if decision.answer:
        lines.append(_ANSWERS[decision.answer])
    return " ".join(lines) or None


def suspicious_words(line: str, decision: Decision, secret: Secret) -> list[str]:
    """Step 1 of the check on every reply. If this finds something, the helper model takes a look."""
    return found_in(line, secret, allowed=decision.version)
