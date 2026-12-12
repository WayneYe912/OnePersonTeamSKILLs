# OnePersonTeamSKILLs

用这套技能，你可以让编码 Agent 从一个产品想法开始，写需求、做开发，最后交给你一个能运行的产品。

<a id="quickstart"></a>
## 开发新产品：复制这段话发给 Agent

在编码 Agent 里打开本仓库，原样发送下面这段话就能开始。你也可以在末尾加一句自己的想法。

```text
请用本仓库 skills/ 里的技能帮我开发一个新产品。
如果我已经讲过产品想法，就从那里开始；如果还没讲，先问我想解决什么问题。
需求清楚后，写好需求文档、技术方案和测试用例，再开发、测试，最后告诉我怎么运行。
```

不必先写需求文档。如果想法还不成形，先聊聊平时哪件事最麻烦也可以。

完整流程会在指定的产品仓库发起 PR。只想在本机开发，可以在提示词末尾加一句：“本次明确仅本地，不提交、不推送、不创建 PR。”

**还没下载仓库？** 运行下面的命令，再用能读写本地文件、执行命令的编码 Agent 打开 `OnePersonTeamSKILLs` 目录。无需全局安装技能。

```bash
git clone https://github.com/WayneYe912/OnePersonTeamSKILLs.git
cd OnePersonTeamSKILLs
```

<a id="use-any-skill"></a>
## 单独使用一个技能：选一段复制

下面五段可以分别使用，无需从头按顺序执行。如果技能仓库和产品仓库不在同一目录，先让 Agent 能访问它们。

**[需求分析](skills/requirement-analysis/SKILL.md) · 把想法写成需求文档**

```text
请用 skills/requirement-analysis 帮我写一份产品需求文档。如果我还没说想做什么，先问我想解决什么问题，再一起理清第一版要做哪些功能。
```

**[技术方案](skills/technical-design/SKILL.md) · 决定功能怎么实现**

```text
请用 skills/technical-design 把我的需求写成技术方案，说明怎么实现、怎么验证。如果还不清楚我要做哪个功能，先问我。
```

**[测试用例](skills/test-case-design/SKILL.md) · 列出怎么测、怎样算通过**

```text
请用 skills/test-case-design 根据我的需求文档写测试用例，列出操作步骤和预期结果。找不到文档时，先问我有没有现成的，或要不要一起补写。
```

**[产品开发](skills/product-development/SKILL.md) · 把需求和方案做成能运行的产品**

```text
请用 skills/product-development 按我的需求文档和技术方案开发并测试，告诉我怎么运行。缺哪份文档就问我；还没指定项目时，先问我代码放在哪里。
```

**[Git 工作流](skills/git-workflow/SKILL.md) · 为自己的开发任务建分支**

```text
请用 skills/git-workflow 从最新 main 为我这次开发准备分支，已有本任务分支就沿用。如果还不知道是哪个仓库、要做什么改动，先问我。
```

想先看交付物的样子，可以打开[需求文档示例](skills/requirement-analysis/assets/团队待办需求分析示例.html)、[技术方案示例](skills/technical-design/assets/团队待办技术方案示例.html)和[测试用例示例](skills/test-case-design/assets/测试用例示例.md)。前两份下载后可用浏览器离线查看。

<a id="skill-details"></a>
## 从需求到交付

**完整开发流程。** Agent 先写 PRD，再根据同一版 PRD 并行写技术方案和测试用例。如果工具不支持并行，可以分开执行；两份文档都通过检查才开始开发。它们与 PRD 共用一个任务目录，分别登记到 `pipeline.json`。PRD 变了，就要重新核对方案和用例。单独调用开发技能时需要 PRD 和技术方案，用例可选；单独设计用例只需 PRD。缺必需材料时，Agent 会先问你要不要补写。详见[文档交接规则](skills/product-development/references/handoff.md)。

**在产品仓库发 PR。** 指定目标仓库和改动范围后，Agent 开工前从最新 main 建开发分支，已有本任务分支就沿用。研发结束后自动衔接 `git-workflow`：提交本次改动，合并最新 main，重新验证，再推送并返回 PR 链接。如果主干和分支的功能不能同时保留，它会先问你保留哪边。单独写文档不会提交或推送；所有技能都不会自动合并 PR 或部署。

<a id="local-checks"></a>
## 在本地验证技能

日常使用只需发上面的提示词。维护技能时，可以在仓库根目录运行以下命令。内置脚本使用 Python 3.9+ 标准库，无需安装第三方包；Windows 下可把 `python3` 换成 `python`。

```bash
python3 -B skills/requirement-analysis/scripts/check.py skills/requirement-analysis/assets/example.json
python3 -B skills/requirement-analysis/scripts/render.py skills/requirement-analysis/assets/example.json --output requirement-analysis-demo.html
python3 -B skills/technical-design/scripts/check.py skills/technical-design/assets/example.json
python3 -B skills/technical-design/scripts/render.py skills/technical-design/assets/example.json --output technical-design-demo.html
python3 -B skills/test-case-design/scripts/cases.py check skills/test-case-design/assets/example-cases.json
python3 -B skills/product-development/scripts/pipeline.py --help
python3 -B skills/git-workflow/scripts/inspect_repo.py --repo .
```

渲染器默认不覆盖已有文件。结构检查通过后，还要打开成稿，核对业务规则、图表和文字。Git 检查脚本只读本地状态，不会拉取远端更新；推送和创建 PR 需要目标平台的工具、登录和权限。

分别运行五个技能的回归测试：

```bash
python3 -B -m unittest discover -s skills/requirement-analysis/tests -v
python3 -B -m unittest discover -s skills/technical-design/tests -v
python3 -B -m unittest discover -s skills/test-case-design/tests -v
python3 -B -m unittest discover -s skills/product-development/tests -v
python3 -B -m unittest discover -s skills/git-workflow/tests -v
```
