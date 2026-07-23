# ACM 学习助手

这是一个运行在 AstrBot 上的 ACM 学习助手插件，主要服务 QQ 私聊用户。

插件会让每个用户绑定自己的 Codeforces 账号，根据历史提交记录和 Codeforces rating 自动分析学习水平、薄弱题型、题型通过率以及做题困难程度，然后每天推荐适合的题目。

纯 vibe 无 coding，一切解释权归豆包所有。

## 功能

- 每个用户独立绑定 Codeforces handle。
- 分析每道题首次通过前提交了多少次，以及各种失败结果。
- 分析用户较少接触和通过率较低的题型。
- 根据 Codeforces rating 和历史提交自动判断用户水平。
- 每天早上推荐题目，晚上提醒提交训练反馈。
- 每个用户可以设置每日题量、提醒时间和时区。
- 用户可以随时删除自己的全部数据。

插件不询问训练目标、每周训练时间或用户自我评价。所有用户的默认目标都是提升自己。

## 可用命令

| 命令 | 说明 |
| --- | --- |
| `/acm_help` | 查看功能和命令帮助 |
| `/acm_start` | 首次绑定账号并设置每日题量 |
| `/acm_today` | 查看今日推荐题目 |
| `/acm_checkin` | 主动获取今日推荐题目 |
| `/acm_feedback 内容` | 提交今日训练反馈 |
| `/acm_profile` | 查看系统分析的学习画像 |
| `/acm_settings 题量 早上时间 晚上时间 时区` | 修改提醒设置 |
| `/acm_reset` | 删除自己的全部数据 |

首次使用示例：

```text
/acm_start
LeAf146
3
```

默认每天 `08:00` 推荐题目、`22:00` 提醒反馈，默认时区为 `Asia/Shanghai`。例如：

```text
/acm_settings 3 08:00 22:00 Asia/Shanghai
```

## 安装

AstrBot 版本要求为 `4.26.7` 或更高，并使用 QQ 官方 WebSocket 适配器。

将插件 ZIP 上传到 AstrBot WebUI 的插件管理页面。ZIP 根目录必须直接包含：

```text
main.py
metadata.yaml
_conf_schema.json
requirements.txt
acm_assistant/
```

插件依赖会由 AstrBot 根据 `requirements.txt` 自动安装。安装后重载插件，然后在 QQ 私聊中发送 `/acm_help`。

## 数据与隐私

插件数据保存在 AstrBot 的 `data/plugin_data/astrbot_plugin_acm/` 目录中。个人画像只通过私聊处理，不应在群聊中使用建档和反馈功能。发送 `/acm_reset` 会删除当前用户的绑定、画像、推荐记录和反馈数据。

## 开发

核心画像和推荐逻辑位于 `acm_assistant/core.py`，Codeforces API 客户端位于 `acm_assistant/codeforces.py`，SQLite 数据层位于 `acm_assistant/storage.py`。

开发依赖安装：

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest
ruff format .
ruff check .
```
