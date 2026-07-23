# 仓库指南

## 项目结构与模块组织

本仓库用于维护 AstrBot 插件开发文档。主要 Markdown 页面位于 `dev/`；主插件指南是 `dev/star/plugin-new.md`，专题指南位于 `dev/star/guides/`，平台和 API 参考文档包括 `dev/openapi.md` 与 `dev/plugin-platform-adapter.md`。插件市场规范位于 `dev/plugin-market/`。新增页面时，请放在对应主题目录，并同步更新相关索引或交叉引用。

## 构建、测试与开发命令

当前没有构建系统、依赖清单或自动化测试配置。请使用支持 Markdown 的编辑器或渲染器在本地检查改动，并可使用 `rg` 搜索链接和标题，例如：

```bash
rg '\\]\\([^)]*\\)' dev/
rg '^#{1,6} ' dev/
```

如果文档改动包含插件代码示例，请在使用该示例的插件项目中运行 `ruff format` 和 `ruff check` 进行格式化与检查。通过本地 AstrBot 安装运行示例，并使用插件热重载验证行为。

## 编码风格与命名约定

使用 UTF-8 编码的 Markdown、ATX 标题、简短段落，以及带语言标记的围栏代码块，例如 `python`、`bash` 或 `yaml`。除非页面明确面向英文读者，否则遵循现有中文文档风格。插件名称应简短、全部使用小写，推荐以 `astrbot_plugin_` 开头；插件示例应使用 `main.py`、`metadata.yaml` 和 `requirements.txt`。保留相对链接和现有提示块格式（`[!NOTE]`、`[!TIP]`、`[!WARNING]`）。

## 测试指南

仓库没有测试套件或覆盖率要求。提交前请检查 Markdown 渲染效果、代码块、相对链接和表格格式。对于包含行为说明的插件示例，请在 AstrBot 中验证对应功能；涉及兼容性时，应注明测试使用的 AstrBot 版本。

## 提交与 Pull Request 指南

当前工作区没有可用的 Git 元数据，因此无法确认仓库特有的提交规范。请使用简洁的祈使句提交信息，例如 `docs: clarify plugin dependency setup`。Pull Request 应说明文档改动范围、列出修改的页面、关联相关 Issue，并注明已执行的验证。只有在渲染页面或界面行为发生变化时才需要附加截图。

## 配置与内容安全

不要记录或提交真实的机器人令牌、凭据、私有 URL 或用户数据。插件持久化数据应存放在 AstrBot 的 `data` 目录，而不是插件目录中；插件文档中的网络请求应推荐使用 `aiohttp` 或 `httpx` 等异步 HTTP 客户端，不要使用 `requests`。
