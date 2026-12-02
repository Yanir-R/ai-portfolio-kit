"""A question asked from a project page, and the turns after it.

The project page sends "Tell me about <project>: what was built and what was
hard?" to the home chat. On 2026-12-01 that question about Trinity Agent was
answered without Trinity Agent's write-up: "Trinity" is in three project names,
"agent" is in nearly every document, and "hard" happened to be in three other
write-ups. The follow-up "how much does it cost?" then went to whichever
documents use the word "cost". These pin both, and the second call that keeps
a stalled model from holding the visitor for half a minute.
"""

import threading
import time
from types import SimpleNamespace

import pytest

import context
import gemini_helper
import prompt
import selection

TEMPLATES = {
    "he": "ספר לי על {}: מה בנית ומה היה קשה?",
    "en": "Tell me about {}: what did you build and what was hard?",
}
FOLLOW_UP = {"he": "כמה זה עולה?", "en": "How much would that cost?"}


def _projects(language):
    return [s for s in context.get_knowledge(language).sections if s.source == "project"]


def _sent(chosen):
    return [(d["kind"], d["slug"]) for d in chosen.knowledge.documents]


@pytest.mark.parametrize("language", ["he", "en"])
def test_the_project_page_question_reaches_that_project_and_no_other(language):
    knowledge = context.get_knowledge(language)
    for project in _projects(language):
        chosen = selection.select(TEMPLATES[language].format(project.title), knowledge)
        projects = [slug for kind, slug in _sent(chosen) if kind == "project"]
        assert projects == [project.slug], project.title


@pytest.mark.parametrize("language", ["he", "en"])
def test_a_follow_up_without_a_name_stays_on_the_project_asked_about(language):
    knowledge = context.get_knowledge(language)
    for project in _projects(language):
        first = TEMPLATES[language].format(project.title)
        chosen = selection.select(
            FOLLOW_UP[language], knowledge, history=[first], asked_before=[first]
        )
        assert ("project", project.slug) in _sent(chosen), project.title


HARD = {"he": "## מה היה קשה", "en": "## What was hard"}


@pytest.mark.parametrize("language", ["he", "en"])
def test_what_was_hard_reaches_the_chat_with_its_project(language):
    knowledge = context.get_knowledge(language)
    written = [p for p in _projects(language) if HARD[language] in p.body]
    # Every project but this site itself, whose write-up is still being lived.
    assert len(written) == len(_projects(language)) - 1
    for project in written:
        chosen = selection.select(TEMPLATES[language].format(project.title), knowledge)
        sent = [s for s in chosen.knowledge.sections if s.slug == project.slug]
        assert sent and HARD[language] in sent[0].body, project.title


def test_a_follow_up_that_names_another_project_moves_to_it():
    knowledge = context.get_knowledge("en")
    first = TEMPLATES["en"].format("Trinity Agent")
    chosen = selection.select(
        "And what about Review Engine?", knowledge, history=[first], asked_before=[first]
    )
    projects = [slug for kind, slug in _sent(chosen) if kind == "project"]
    assert projects == ["review-engine"]


def test_only_the_visitors_turns_carry_a_name():
    knowledge = context.get_knowledge("en")
    # The agent's reply names a project; the visitor never did.
    chosen = selection.select(
        FOLLOW_UP["en"],
        knowledge,
        history=["What do you do?", "Yanir builds agents, like Trinity Agent."],
        asked_before=["What do you do?"],
    )
    assert ("project", "trinity-agent") not in _sent(chosen)


def test_the_piece_being_read_stays_when_a_project_is_named():
    knowledge = context.get_knowledge("en")
    chosen = selection.select(
        "How does this relate to PersonaKit and Trinity Agent?",
        knowledge,
        pinned="agents-ask-approval",
    )
    sent = _sent(chosen)
    assert ("writing", "agents-ask-approval") in sent
    assert ("project", "personakit") in sent
    assert ("project", "trinity-agent") in sent


@pytest.mark.parametrize("language", ["he", "en"])
def test_a_price_follow_up_sends_the_project_and_the_profile_only(language):
    knowledge = context.get_knowledge(language)
    first = TEMPLATES[language].format("Trinity Agent")
    chosen = selection.select(
        FOLLOW_UP[language], knowledge, history=[first], asked_before=[first]
    )
    sent = _sent(chosen)
    assert ("project", "trinity-agent") in sent
    assert all(kind == "profile" or slug == "trinity-agent" for kind, slug in sent)


@pytest.mark.parametrize("language", ["he", "en"])
def test_a_price_question_on_its_own_is_answered_from_the_profile(language):
    # How Yanir prices work is in the profile; documents that happen to use
    # the word "cost" add nothing to that answer.
    chosen = selection.select(FOLLOW_UP[language], context.get_knowledge(language))
    assert all(kind == "profile" for kind, _ in _sent(chosen))
    assert ("profile", "work-with-me") in _sent(chosen)


def test_a_price_question_about_a_post_still_reaches_the_post():
    chosen = selection.select(
        "How much did that Cursor session cost?", context.get_knowledge("en")
    )
    assert ("writing", "cursor-token-burn") in _sent(chosen)


def test_the_rules_never_ask_for_an_email_address():
    # The site shows its own contact buttons; the rules say so, and an
    # "I'll pass it on by email" line elsewhere in them contradicted it.
    assert "by email" not in prompt.RULES


def _answered(text="An answer."):
    candidate = SimpleNamespace(finish_reason=SimpleNamespace(name="STOP"))
    return SimpleNamespace(text=text, candidates=[candidate], usage_metadata=None)


def test_a_stalled_call_is_sent_again_and_the_faster_answer_wins(
    monkeypatch, stub_gemini, stub_knowledge
):
    monkeypatch.setattr(gemini_helper, "HEDGE_AFTER_SECONDS", 0.05)
    released = threading.Event()

    def stalled():
        released.wait(2)
        return _answered("Slow.")

    models = stub_gemini(stalled, lambda: _answered("Fast."))
    started = time.monotonic()

    answer = gemini_helper.get_gemini_response("key", "q", stub_knowledge)
    released.set()

    assert answer.text == "Fast."
    assert answer.hedged
    assert models.tried == [gemini_helper.MODELS[0]] * 2
    assert time.monotonic() - started < 1


def test_a_prompt_call_is_not_sent_twice(monkeypatch, stub_gemini, stub_knowledge):
    monkeypatch.setattr(gemini_helper, "HEDGE_AFTER_SECONDS", 0.5)
    models = stub_gemini(_answered())

    answer = gemini_helper.get_gemini_response("key", "q", stub_knowledge)

    assert not answer.hedged
    assert len(models.tried) == 1


def test_a_failed_second_call_does_not_cost_the_first_answer(
    monkeypatch, stub_gemini, stub_knowledge
):
    monkeypatch.setattr(gemini_helper, "HEDGE_AFTER_SECONDS", 0.05)

    def slow():
        time.sleep(0.2)
        return _answered("Slow but fine.")

    def broken():
        raise RuntimeError("second call failed")

    stub_gemini(slow, broken)

    answer = gemini_helper.get_gemini_response("key", "q", stub_knowledge)

    assert answer.text == "Slow but fine."
