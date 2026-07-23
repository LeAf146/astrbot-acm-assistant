"""Pure data processing and deterministic recommendation rules."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from statistics import median
from typing import Iterable


@dataclass(frozen=True)
class Submission:
    problem_id: str
    tags: tuple[str, ...] = ()
    rating: int | None = None
    verdict: str = ""
    timestamp: int = 0


@dataclass(frozen=True)
class Problem:
    problem_id: str
    name: str
    tags: tuple[str, ...] = ()
    rating: int | None = None
    url: str = ""


@dataclass
class ProblemStats:
    problem_id: str
    tags: tuple[str, ...]
    rating: int | None
    attempts: int = 0
    accepted: bool = False
    attempts_to_ac: int | None = None
    verdicts: dict[str, int] = field(default_factory=dict)


@dataclass
class TagStats:
    tag: str
    attempted_problems: int = 0
    solved_problems: int = 0
    total_attempts: int = 0
    total_failures: int = 0
    total_attempts_to_ac: int = 0
    solved_with_retries: int = 0

    @property
    def solve_rate(self) -> float:
        if not self.attempted_problems:
            return 0.0
        return self.solved_problems / self.attempted_problems

    @property
    def average_attempts_to_ac(self) -> float:
        if not self.solved_problems:
            return 0.0
        return self.total_attempts_to_ac / self.solved_problems


@dataclass
class UserProfile:
    problem_stats: dict[str, ProblemStats]
    tag_stats: dict[str, TagStats]
    weak_tags: list[str]
    underrepresented_tags: list[str]
    hard_problems: list[str]


def build_problem_stats(submissions: Iterable[Submission]) -> dict[str, ProblemStats]:
    """Aggregate submissions, counting attempts through the first accepted run."""
    grouped: dict[str, list[Submission]] = defaultdict(list)
    for submission in submissions:
        grouped[submission.problem_id].append(submission)

    result: dict[str, ProblemStats] = {}
    for problem_id, records in grouped.items():
        records.sort(key=lambda item: item.timestamp)
        first = records[0]
        first_ac_index = next(
            (index for index, item in enumerate(records) if item.verdict == "OK"),
            None,
        )
        counted_records = records[: first_ac_index + 1] if first_ac_index is not None else records
        stats = ProblemStats(
            problem_id=problem_id,
            tags=first.tags,
            rating=first.rating,
            attempts=len(counted_records),
            accepted=first_ac_index is not None,
            attempts_to_ac=len(counted_records) if first_ac_index is not None else None,
        )
        for record in counted_records:
            stats.verdicts[record.verdict] = stats.verdicts.get(record.verdict, 0) + 1
        result[problem_id] = stats
    return result


def build_profile(submissions: Iterable[Submission], min_sample: int = 3) -> UserProfile:
    problem_stats = build_problem_stats(submissions)
    tag_stats: dict[str, TagStats] = {}
    for problem in problem_stats.values():
        for tag in problem.tags:
            stats = tag_stats.setdefault(tag, TagStats(tag))
            stats.attempted_problems += 1
            stats.total_attempts += problem.attempts
            stats.total_failures += max(problem.attempts - (1 if problem.accepted else 0), 0)
            if problem.accepted:
                stats.solved_problems += 1
                stats.total_attempts_to_ac += problem.attempts_to_ac or 0
                if (problem.attempts_to_ac or 0) >= 3:
                    stats.solved_with_retries += 1

    sampled = [item.attempted_problems for item in tag_stats.values() if item.attempted_problems >= min_sample]
    typical_count = median(sampled) if sampled else float(min_sample)
    weak_tags = sorted(
        item.tag for item in tag_stats.values()
        if item.attempted_problems >= min_sample and item.solve_rate < 0.5
    )
    underrepresented_tags = sorted(
        item.tag for item in tag_stats.values()
        if item.attempted_problems >= min_sample
        and typical_count >= min_sample
        and item.attempted_problems < typical_count
    )
    hard_problems = sorted(
        item.problem_id for item in problem_stats.values()
        if item.accepted and (item.attempts_to_ac or 0) >= 3
    )
    return UserProfile(problem_stats, tag_stats, weak_tags, underrepresented_tags, hard_problems)


def recommend_problems(
    problems: Iterable[Problem],
    profile: UserProfile,
    *,
    user_rating: int | None = None,
    target_tags: Iterable[str] = (),
    daily_count: int = 3,
    recent_ids: Iterable[str] = (),
) -> list[Problem]:
    """Select deterministic candidates; an LLM may explain these results later."""
    recent = set(recent_ids)
    solved = {key for key, value in profile.problem_stats.items() if value.accepted}
    targets = set(target_tags)
    weak = set(profile.weak_tags)
    underrepresented = set(profile.underrepresented_tags)
    scored: list[tuple[float, Problem]] = []
    for problem in problems:
        if problem.problem_id in solved or problem.problem_id in recent:
            continue
        score = 40 * len(set(problem.tags) & targets)
        score += 30 * len(set(problem.tags) & weak)
        score += 20 * len(set(problem.tags) & underrepresented)
        if user_rating is not None and problem.rating is not None:
            difference = problem.rating - user_rating
            if -100 <= difference <= 300:
                score += 25 - abs(difference - 100) / 10
            else:
                score -= min(abs(difference), 500) / 10
        scored.append((score, problem))
    scored.sort(key=lambda pair: (-pair[0], pair[1].problem_id))
    return [problem for _, problem in scored[: max(0, daily_count)]]

