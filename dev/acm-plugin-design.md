# ACM 学习助手插件设计

## 目标

插件面向 QQ 私聊中的 ACM 用户。用户首次绑定 Codeforces handle 后，插件读取历史提交和 rating，分析题目难度、标签、首次通过所需提交次数和失败结果，自动判断用户水平并形成学习画像。插件每天按用户设置推送题目，并在晚上收集完成情况和困难点。所有用户的训练目标均为提升自己，不在建档时重复询问。

## 命令

| 命令 | 用途 |
| --- | --- |
| `/acm_help` | 查看插件功能和命令帮助 |
| `/acm_start` | 首次绑定 Codeforces 并设置每日题量 |
| `/acm_checkin` | 主动开始今日训练 |
| `/acm_today` | 查看今日推荐 |
| `/acm_feedback` | 提交或修改训练反馈 |
| `/acm_settings` | 设置题量、提醒时间和时区 |
| `/acm_profile` | 查看画像摘要 |
| `/acm_reset` | 删除全部个人数据 |

敏感流程只允许私聊。群聊中只返回转私聊提示。

## 推荐与画像

每道题统计首次通过前的提交次数、各类 verdict、题目 rating 和 tags。每个标签聚合尝试题数、解决题数、解决率、失败提交数和平均首次通过提交次数。

- 至少尝试 3 道题且解决率低于 50% 的标签，标记为低通过率标签。
- 尝试题数低于用户标签样本中位数的标签，标记为接触较少；样本不足时不做结论。
- 首次通过需要至少 3 次提交的题目，记录为困难题。
- 推荐优先考虑低通过率标签和接触较少标签，再匹配用户 rating 上浮 0--300 的题目。
- 排除已解决、近期已推荐和重复练习过多的题目。

规则引擎直接确定题目，不依赖 LLM。Codeforces 不可用时向用户返回明确的重试提示。

## 数据与配置

SQLite 数据库位于 `data/plugin_data/astrbot_plugin_acm/`。保存用户绑定、提交摘要、画像、反馈、推荐历史和提醒设置。`/acm_reset` 删除该用户的全部记录。

每个用户可独立设置题量、早间推荐时间、晚间反馈时间和 IANA 时区。默认时间为北京时间 `08:00` 和 `22:00`，默认题量为 3 道。

## 开发与验证

```bash
python3 -m pip install -r requirements-dev.txt
python -m pytest
ruff format .
ruff check .
```

核心画像和推荐逻辑位于 `acm_assistant/core.py`，Codeforces 请求位于 `acm_assistant/codeforces.py`，SQLite 操作位于 `acm_assistant/storage.py`。插件使用 QQ 官方 WebSocket 适配器（`qq_official`）。在 AstrBot 中安装依赖后，将插件放入 `data/plugins/`，通过 WebUI 热重载验证 QQ 私聊命令和主动消息。
