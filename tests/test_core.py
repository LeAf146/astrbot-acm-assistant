from acm_assistant.core import Problem, Submission, build_profile, recommend_problems


def test_attempts_until_first_acceptance_and_tag_metrics():
    profile = build_profile([
        Submission("1A", ("math",), 800, "WRONG_ANSWER", 1),
        Submission("1A", ("math",), 800, "OK", 2),
        Submission("1B", ("math", "greedy"), 900, "WRONG_ANSWER", 3),
        Submission("1C", ("greedy",), 900, "OK", 4),
    ])

    assert profile.problem_stats["1A"].attempts_to_ac == 2
    assert profile.tag_stats["math"].total_attempts == 3
    assert profile.tag_stats["math"].solve_rate == 0.5


def test_low_sample_tags_are_not_marked_weak():
    profile = build_profile([
        Submission("1A", ("dp",), 1000, "WRONG_ANSWER", 1),
        Submission("1B", ("dp",), 1000, "OK", 2),
    ])
    assert profile.weak_tags == []


def test_recommendation_excludes_solved_and_recent_problems():
    profile = build_profile([
        Submission("1A", ("math",), 800, "OK", 1),
        Submission("1B", ("graphs",), 900, "WRONG_ANSWER", 2),
        Submission("1C", ("graphs",), 900, "WRONG_ANSWER", 3),
        Submission("1D", ("graphs",), 900, "WRONG_ANSWER", 4),
    ])
    problems = [
        Problem("1A", "solved", ("math",), 800),
        Problem("1B", "recent", ("graphs",), 900),
        Problem("2A", "weak", ("graphs",), 1000),
        Problem("2B", "other", ("math",), 1000),
    ]
    result = recommend_problems(problems, profile, user_rating=900, recent_ids={"1B"}, daily_count=2)
    assert [item.problem_id for item in result] == ["2A", "2B"]

