import pytest

from app.directing import interpret
from app.pipeline import choose_clips


def test_brief_resolves_natural_language_without_reading_quoted_topic_as_a_command():
    overrides, direction = interpret(
        'Make two 20-second clips about "captions and framing" in 720p. '
        "Use center crop and turn off captions. Avoid sponsor messages."
    )
    assert overrides == {"count": 2, "length": 20, "captions": False, "framing": "crop", "resolution": 720}
    assert direction.focus == "captions and framing"
    assert direction.avoid == "sponsor messages"


@pytest.mark.parametrize(
    "prompt", ["Make eight clips", "Make 120-second clips", "Use 0:40 to 0:25", "Add a new soundtrack"]
)
def test_invalid_or_unsupported_instructions_explain_how_to_revise(prompt):
    with pytest.raises(ValueError, match=r"Ask for|Give a timestamp|Try asking"):
        interpret(prompt)


def test_selects_matching_speech_and_leaves_out_excluded_moments():
    segments = [
        {"start": 0, "end": 12, "text": "Why this unusual lens changed everything", "words": []},
        {"start": 15, "end": 27, "text": "Camera settings from our sponsor messages", "words": []},
        {"start": 30, "end": 42, "text": "Camera settings for low light shooting", "words": []},
    ]
    settings, direction = interpret("One 15-second clip about camera settings. Avoid sponsor messages.")
    clips = choose_clips(segments, 45, settings["length"], settings["count"], direction)
    assert len(clips) == 1
    assert clips[0]["start"] == pytest.approx(29.88)
    assert clips[0]["reason"] == "Matches your topic"


def test_absent_topic_does_not_silently_return_unrelated_highlight():
    _, direction = interpret("Focus on snowboarding")
    segments = [{"start": 0, "end": 12, "text": "Why lenses matter", "words": []}]
    with pytest.raises(ValueError, match="No clip matched"):
        choose_clips(segments, 15, 15, 1, direction)


def test_exact_range_cuts_silent_video_and_rejects_out_of_bounds_ranges():
    settings, direction = interpret("Make a 5-second clip from 0:04 to 0:09 without captions. Do not crop.")
    assert settings["captions"] is False and settings["framing"] == "fit"
    clips = choose_clips([], 12, settings["length"], settings["count"], direction)
    assert [(clip["start"], clip["end"]) for clip in clips] == [(4, 9)]
    with pytest.raises(ValueError, match="extends past"):
        choose_clips([], 8, settings["length"], settings["count"], direction)
