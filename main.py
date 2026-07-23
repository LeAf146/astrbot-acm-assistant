"""AstrBot entry point for the ACM learning assistant."""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.star import Context, Star, register
from astrbot.core.utils.astrbot_path import get_astrbot_data_path
from astrbot.core.utils.session_waiter import SessionController, session_waiter

from .acm_assistant.codeforces import CodeforcesClient, CodeforcesError
from .acm_assistant.core import ProblemStats, TagStats, UserProfile, build_profile, recommend_problems
from .acm_assistant.storage import Storage


DEFAULT_SETTINGS = {
    "daily_count": 3,
    "morning": "08:00",
    "evening": "22:00",
    "timezone": "Asia/Shanghai",
    "last_morning": "",
    "last_evening": "",
}


@register("astrbot_plugin_acm", "community", "Codeforces 画像与每日题目推荐", "0.1.0")
class ACMPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config
        data_dir = Path(get_astrbot_data_path()) / "plugin_data" / self.name
        self.storage = Storage(data_dir / "acm.sqlite3")
        self.client = CodeforcesClient(config.get("codeforces_api_base", "https://codeforces.com/api"))
        self._task = asyncio.create_task(self._scheduler())

    @staticmethod
    def _private_only(event: AstrMessageEvent) -> bool:
        return not bool(event.get_group_id())

    @staticmethod
    def _user_id(event: AstrMessageEvent) -> str:
        return str(event.get_sender_id())

    @staticmethod
    def _settings(user: dict | None) -> dict:
        settings = dict(DEFAULT_SETTINGS)
        if user:
            settings.update(user.get("settings", {}))
        return settings

    @staticmethod
    def _profile_from_json(payload: dict) -> UserProfile:
        problems = {key: ProblemStats(**value) for key, value in payload["problem_stats"].items()}
        tags = {key: TagStats(**value) for key, value in payload["tag_stats"].items()}
        return UserProfile(problems, tags, payload["weak_tags"], payload["underrepresented_tags"], payload["hard_problems"])

    @staticmethod
    async def _collect(event: AstrMessageEvent, prompts: list[str]) -> list[str] | None:
        answers: list[str] = []

        @session_waiter(timeout=600, record_history_chains=False)
        async def waiter(controller: SessionController, current_event: AstrMessageEvent):
            answer = current_event.message_str.strip()
            if answer in {"取消", "退出"}:
                controller.stop()
                return
            answers.append(answer)
            if len(answers) == len(prompts):
                controller.stop()
                return
            await current_event.send(current_event.plain_result(prompts[len(answers)]))

        try:
            await event.send(event.plain_result(prompts[0]))
            await waiter(event)
        except TimeoutError:
            await event.send(event.plain_result("问答超时，已取消本次流程。"))
            return None
        finally:
            event.stop_event()
        if len(answers) != len(prompts):
            await event.send(event.plain_result("本次流程已取消。"))
            return None
        return answers

    async def _build_user_profile(self, handle: str) -> tuple[dict, UserProfile]:
        info = await self.client.user_info(handle)
        submissions = await self.client.user_submissions(handle)
        profile = build_profile(submissions)
        payload = asdict(profile)
        payload["user_rating"] = info.get("rating")
        payload["handle"] = info.get("handle", handle)
        payload["level"] = self._infer_level(info.get("rating"), profile)
        return payload, profile

    @staticmethod
    def _infer_level(rating: int | None, profile: UserProfile) -> str:
        if rating is None:
            return f"暂无 Codeforces rating，已根据 {len(profile.problem_stats)} 道历史题目建立初步画像"
        ranks = [
            (3000, "Legendary Grandmaster"), (2600, "International Grandmaster"),
            (2400, "Grandmaster"), (2300, "International Master"),
            (2100, "Master"), (1900, "Candidate Master"),
            (1600, "Expert"), (1400, "Specialist"),
            (1200, "Pupil"), (0, "Newbie"),
        ]
        rank = next(name for minimum, name in ranks if rating >= minimum)
        return f"{rank}（rating {rating}，已分析 {len(profile.problem_stats)} 道历史题目）"

    @staticmethod
    def _problem_text(problems) -> str:
        if not problems:
            return "暂时没有找到符合条件的题目，请稍后重试或调整每日题量。"
        lines = ["今日推荐题目："]
        for index, problem in enumerate(problems, 1):
            rating = f"，难度 {problem.rating}" if problem.rating else ""
            tags = ", ".join(problem.tags) or "无标签"
            lines.append(f"{index}. {problem.name} ({problem.problem_id}){rating}\n   标签：{tags}\n   {problem.url}")
        return "\n".join(lines)

    async def _recommend_for_user(self, user: dict, day: str | None = None) -> str:
        if not user.get("profile"):
            return "你还没有完成建档，请先发送 /acm_start。"
        profile = self._profile_from_json(user["profile"])
        settings = self._settings(user)
        try:
            problems = await self.client.problemset()
            recommendations = recommend_problems(
                problems,
                profile,
                user_rating=user["profile"].get("user_rating"),
                target_tags=user["profile"].get("target_tags", []),
                daily_count=int(settings["daily_count"]),
                recent_ids=self.storage.recent_problem_ids(user["user_id"]),
            )
        except CodeforcesError as exc:
            return str(exc)
        recommendation_day = day or datetime.now().date().isoformat()
        self.storage.save_recommendation(user["user_id"], recommendation_day, [item.problem_id for item in recommendations])
        return self._problem_text(recommendations)

    @filter.command("acm_start")
    async def start(self, event: AstrMessageEvent):
        """开始建档并绑定用户自己的 Codeforces 账号。"""
        if not self._private_only(event):
            yield event.plain_result("请在私聊中使用 /acm_start，用户画像不会在群聊中收集。")
            return
        answers = await self._collect(event, [
            "请发送你的 Codeforces handle（例如 LeAf146）。输入“取消”可退出。",
            "每天希望推荐几道题？请输入 1-20 之间的正整数。",
        ])
        if answers is None:
            return
        handle, daily_text = answers
        try:
            daily_count = max(1, min(20, int(daily_text)))
            profile_payload, _ = await self._build_user_profile(handle)
        except (ValueError, CodeforcesError) as exc:
            yield event.plain_result(f"建档失败：{exc}\n请检查 handle 或每日题量后重新发送 /acm_start。")
            return
        user_id = self._user_id(event)
        settings = dict(DEFAULT_SETTINGS)
        settings["daily_count"] = daily_count
        self.storage.upsert_user(user_id, event.unified_msg_origin, handle=profile_payload["handle"], profile=profile_payload, settings=settings)
        yield event.plain_result(
            f"已绑定 Codeforces 用户 {profile_payload['handle']}，共分析 {len(profile_payload['problem_stats'])} 道历史题目。\n"
            f"系统判断水平：{profile_payload['level']}。\n"
            "默认每天 08:00 推荐、22:00 收集反馈。可使用 /acm_settings 修改。"
        )

    @filter.command("acm_help")
    async def help(self, event: AstrMessageEvent):
        """介绍插件功能和可用命令。"""
        yield event.plain_result(
            "ACM 学习助手功能：绑定 Codeforces 后，分析历史提交和 rating，识别薄弱题型并每天推荐题目。\n\n"
            "可用命令：\n"
            "/acm_start：首次绑定账号并设置每日题量\n"
            "/acm_today：查看今日推荐\n"
            "/acm_checkin：主动获取今日推荐\n"
            "/acm_feedback 内容：提交今日训练反馈\n"
            "/acm_profile：查看系统分析的学习画像\n"
            "/acm_settings 题量 早上时间 晚上时间 时区：修改提醒设置\n"
            "/acm_reset：删除自己的全部数据\n\n"
            "插件只在私聊中处理个人数据，默认每天 08:00 推荐、22:00 提醒。"
        )

    @filter.command("acm_checkin")
    async def checkin(self, event: AstrMessageEvent):
        """主动开始今日训练并发送推荐。"""
        if not self._private_only(event):
            yield event.plain_result("请在私聊中完成打卡。")
            return
        user = self.storage.get_user(self._user_id(event))
        if not user:
            yield event.plain_result("请先发送 /acm_start 完成建档。")
            return
        yield event.plain_result(await self._recommend_for_user(user))

    @filter.command("acm_today")
    async def today(self, event: AstrMessageEvent):
        """查看今日推荐题目。"""
        if not self._private_only(event):
            yield event.plain_result("请在私聊中查看个人推荐。")
            return
        user = self.storage.get_user(self._user_id(event))
        yield event.plain_result(await self._recommend_for_user(user) if user else "请先发送 /acm_start 完成建档。")

    @filter.command("acm_feedback")
    async def feedback(self, event: AstrMessageEvent):
        """记录今日训练反馈。"""
        if not self._private_only(event):
            yield event.plain_result("请在私聊中提交个人训练反馈。")
            return
        text = event.message_str.partition(" ")[2].strip()
        if not text:
            yield event.plain_result("用法：/acm_feedback 今天完成了哪些题、用了多久、遇到了什么困难。")
            return
        self.storage.save_feedback(self._user_id(event), datetime.now().date().isoformat(), text)
        yield event.plain_result("已记录今日反馈，后续推荐会参考你的训练情况。")

    @filter.command("acm_settings")
    async def settings(self, event: AstrMessageEvent):
        """设置题量、提醒时间和时区。"""
        parts = event.message_str.split()[1:]
        if len(parts) != 4:
            yield event.plain_result("用法：/acm_settings 题量 早上时间 晚上时间 时区\n例如：/acm_settings 3 08:00 22:00 Asia/Shanghai")
            return
        user = self.storage.get_user(self._user_id(event))
        if not user:
            yield event.plain_result("请先发送 /acm_start 完成建档。")
            return
        try:
            daily_count = max(1, min(20, int(parts[0])))
            for value in parts[1:3]:
                datetime.strptime(value, "%H:%M")
            ZoneInfo(parts[3])
        except (ValueError, ZoneInfoNotFoundError):
            yield event.plain_result("设置格式无效。时间应为 HH:MM，时区应为 IANA 名称，例如 Asia/Shanghai。")
            return
        new_settings = self._settings(user)
        new_settings.update({"daily_count": daily_count, "morning": parts[1], "evening": parts[2], "timezone": parts[3]})
        self.storage.update_settings(user["user_id"], new_settings)
        yield event.plain_result("设置已保存。")

    @filter.command("acm_profile")
    async def profile(self, event: AstrMessageEvent):
        """查看当前学习画像。"""
        user = self.storage.get_user(self._user_id(event))
        if not user or not user.get("profile"):
            yield event.plain_result("请先发送 /acm_start 完成建档。")
            return
        profile = user["profile"]
        tags = profile.get("weak_tags") or ["当前没有足够样本判断薄弱题型"]
        underrepresented = profile.get("underrepresented_tags") or ["暂无"]
        yield event.plain_result(
            f"Codeforces：{user.get('handle')}\n"
            f"系统判断水平：{profile.get('level', '暂无')}\n"
            f"低通过率题型：{', '.join(tags)}\n"
            f"接触较少题型：{', '.join(underrepresented)}\n"
            f"困难题数量：{len(profile.get('hard_problems', []))}"
        )

    @filter.command("acm_reset")
    async def reset(self, event: AstrMessageEvent):
        """删除当前用户的全部插件数据。"""
        self.storage.delete_user(self._user_id(event))
        yield event.plain_result("你的 ACM 学习助手数据已删除。")

    async def _send(self, umo: str, text: str) -> None:
        await self.context.send_message(umo, MessageChain().message(text))

    async def _scheduler(self):
        while True:
            try:
                now_utc = datetime.now().astimezone()
                for user in self.storage.list_users():
                    settings = self._settings(user)
                    try:
                        local_now = now_utc.astimezone(ZoneInfo(settings["timezone"]))
                    except ZoneInfoNotFoundError:
                        continue
                    day = local_now.date().isoformat()
                    minute = local_now.strftime("%H:%M")
                    if minute == settings["morning"] and settings.get("last_morning") != day:
                        await self._send(user["umo"], await self._recommend_for_user(user, day))
                        settings["last_morning"] = day
                        self.storage.update_settings(user["user_id"], settings)
                    if minute == settings["evening"] and settings.get("last_evening") != day:
                        await self._send(user["umo"], "晚上好，请发送 /acm_feedback 提交今天完成的题目、用时和遇到的困难。")
                        settings["last_evening"] = day
                        self.storage.update_settings(user["user_id"], settings)
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                return
            except Exception:
                logger.exception("ACM scheduler failed")
                await asyncio.sleep(30)

    async def terminate(self):
        self._task.cancel()
        await asyncio.gather(self._task, return_exceptions=True)
        self.storage.close()
