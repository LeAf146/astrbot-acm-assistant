"""Small asynchronous Codeforces API client."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import aiohttp

from .core import Problem, Submission


class CodeforcesError(RuntimeError):
    """Raised when Codeforces cannot provide a valid response."""


@dataclass
class CodeforcesClient:
    base_url: str = "https://codeforces.com/api"
    timeout_seconds: float = 15.0

    async def _get(self, method: str, **params: Any) -> Any:
        timeout = aiohttp.ClientTimeout(total=self.timeout_seconds)
        query = {"from" if key == "from_" else key: value for key, value in params.items()}
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(f"{self.base_url}/{method}", params=query) as response:
                    if response.status == 429:
                        raise CodeforcesError("Codeforces API 请求过于频繁，请稍后重试。")
                    if response.status >= 400:
                        raise CodeforcesError(f"Codeforces API 返回 HTTP {response.status}。")
                    payload = await response.json()
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise CodeforcesError("无法连接 Codeforces API，请稍后重试。") from exc
        if payload.get("status") != "OK":
            raise CodeforcesError(payload.get("comment", "Codeforces API 返回错误。"))
        return payload.get("result")

    async def user_info(self, handle: str) -> dict[str, Any]:
        result = await self._get("user.info", handles=handle)
        if not result:
            raise CodeforcesError("未找到该 Codeforces 用户。")
        return result[0]

    async def user_submissions(self, handle: str) -> list[Submission]:
        result = await self._get("user.status", handle=handle, from_=1, count=10000)
        submissions: list[Submission] = []
        for item in result:
            problem = item.get("problem", {})
            contest_id = problem.get("contestId")
            index = problem.get("index")
            if contest_id is None or not index:
                continue
            submissions.append(
                Submission(
                    problem_id=f"{contest_id}{index}",
                    tags=tuple(problem.get("tags", ())),
                    rating=problem.get("rating"),
                    verdict=item.get("verdict", ""),
                    timestamp=item.get("creationTimeSeconds", 0),
                )
            )
        return submissions

    async def problemset(self) -> list[Problem]:
        result = await self._get("problemset.problems")
        return [
            Problem(
                problem_id=f"{item['contestId']}{item['index']}",
                name=item.get("name", ""),
                tags=tuple(item.get("tags", ())),
                rating=item.get("rating"),
                url=f"https://codeforces.com/problemset/problem/{item['contestId']}/{item['index']}",
            )
            for item in result.get("problems", [])
            if item.get("contestId") is not None and item.get("index")
        ]
