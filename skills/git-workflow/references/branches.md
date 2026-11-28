# 从最新 main 创建开发分支

## 入口与范围

执行“从最新 main 新建开发分支”“拉取主干后开一个分支”“开始新功能并自动建分支”，或 product-development 在开工前交接的新任务分支准备。仅创建分支不自动 commit、push 或建 PR；“拉取”指 fetch 远端 main 后以其实际 SHA 为起点，不使用隐式 pull，不要求切到本地 main。

重复调用同一任务已记录的分支时核验并复用，不另开分支或重置其提交。已有本任务开发分支默认继续沿用；主干更新走合并流程，不能每次从 main 重建并丢掉研发提交。用户明确要求新分支时，保留原分支和提交，说明原分支独有提交不会自动进入新分支，不自动 cherry-pick。

## 1. 确定目标与自动命名

1. 按 SKILL.md 的仓库检查核对目标 Git 根、base remote、推送 remote 和 main。未完成 merge/rebase/cherry-pick/revert、unmerged entries、脏子模块或无可恢复状态时停止创建；不能自动 abort 用户操作。
2. 用户给出分支名时保留它，使用 `git check-ref-format --branch <name>` 验证，并拒绝 main、实际保护分支、以 `-` 开头的参数形名称。非法或与已有其他任务分支重名时询问新名称，不暗改用户指定名。
3. 未指定名称时自动沿用仓库命名规则；无约定时按任务生成 `feat/<简短英文主题>`，明确修复/文档任务可用 `fix/`、`docs/`。只用小写字母、数字、连字符和前缀斜杠；中文任务转为简短英文主题，不使用用户身份、私人数据或完整需求原文作为名称。主题不够具体时使用 `feat/new-work`，不为命名要求无关澄清。
4. 查询本地分支（包括其他 worktree）与相关基/推送远端的实际 heads，检查精确重名和 ref 前缀冲突（如已存在 `feat` 导致无法创建 `feat/x`）。远端查询失败不能把它当作“名称未占用”；停下说明缺口。
5. 自动名称冲突时自动加 `-2`、`-3` 等最小可用后缀并重新检查，不覆盖、重置或删除已有分支。若前缀被占用，使用符合仓库规则的无前缀候选（如 `feat-topic-2`）并说明；仓库严格禁止该形式时请用户选名。并发创建导致 Git 拒绝时先检查实际分支归属/状态，再对自动名称换下一个候选，绝不 `switch -C`、`checkout -B` 或 `branch -f`。

## 2. 保护原有工作

- 记录原分支（或 detached HEAD 的确切 SHA）、HEAD、暂存/未暂存/untracked 路径与摘要；创建唯一 create-only 备份 ref 指向原 HEAD，恢复记录仅留在 Git 元数据/Agent 工作区。
- 工作区干净时直接继续。当前为 main 也不修改 main；当前分支有独有提交时保留原分支，不能将“从最新 main 新建”理解为自动携带旧提交。
- 工作区脏时先区分归属。用户明确说“把这些改动带到新分支”时，按 conflicts.md 用唯一 stash 保存 tracked/untracked 和原暂存意图，记确切 OID，再新建分支后 apply --index、核验并处理恢复冲突。不能自动把所有改动当本任务，也不通过 commit main 来保护。
- 未明确如何处理脏工作区时询问实际选项：“保留在原分支，另建干净分支”或“将指定本任务改动带到新分支”。不能静默移动无关改动，也不能 stash 后长期藏起原工作。
- 用户选择保留原工作区时，可在用户允许的项目路径创建独立 worktree，保留原目录、分支与状态，在新 worktree 从最新 main 开分支并交接其真实路径；路径不明确或已有内容时先问，不覆盖。未授权独立 worktree 则等待处理，不自行 clone/复制项目。
- ignored/nested repo/子模块无法由普通 stash 保护时按 conflicts.md 暂停，绝不 clean/reset/强制 checkout。detached HEAD 只在用户明确新建分支且旧 SHA 与状态已保护时可继续；新分支仍基于最新 main，不让旧 detached 提交消失或谎称已携带。

## 3. Fetch 后创建并切换

确认上述范围与状态后依次执行（独立 argv，远端/名称不能拼 shell）：

```bash
git fetch --no-tags <base-remote> refs/heads/main:refs/remotes/<base-remote>/main
git rev-parse --verify refs/remotes/<base-remote>/main^{commit}
git switch --no-track -c <new-branch> <fetched-main-sha>
```

- fetch 失败、main 不存在或远端跟踪 ref 更新被拒绝时停止，不能从旧缓存/本地 main 建分支后称为“最新”；不能擅自把 main 换成 master。main 缺失时按主 Skill 补齐基分支选择。
- 记录本次成功 fetch 的完整 SHA，创建时使用该不可变 SHA，而非执行期间可能移动的 branch/ref。本地 main 和原开发分支不 reset、不 merge、不移动；不需要先 `checkout main && pull`。
- `--no-track` 防止新开发分支误跟踪远端 main；首次实际 push 时才显式绑定同名源远端分支。创建不 push，后续研发/PR 阶段必须再次 fetch main 并按原规则合并更新。
- 创建或切换失败/超时先核对当前 HEAD、分支、worktree、stash 与目标分支是否已生成。只生成分支未切换时说明真实阶段，不能盲重试创建、改名覆盖或自动删除半成品。
- fetch 后仓库仍无本地提交但远端 main 有有效提交，可在干净 unborn 工作区创建新分支；遇到路径碰撞或本地未保护内容停止，不强制覆盖。

## 4. 恢复、核验与交接

1. 未恢复改动前核对当前分支为新名称、HEAD **等于** fetched main SHA、无 unmerged entries/未完成操作、没有错误 upstream。不是仅凭祖先关系就称为从最新 main 创建。
2. 若已获授权带改动，用确切 stash OID `apply --index`，保留备份，不 pop/drop。核对 staged/unstaged/untracked 的内容与意图；恢复冲突按双方功能保留原则处理，功能互斥先问。未恢复完整或无法可靠验证时标记 blocked，不自动 commit/push/PR。
3. 运行目标项目的必要基线检查，将 fetched main SHA、初始分支 SHA、实际分支名、created/reused 状态、真实 worktree 路径、原工作保护/恢复情况交接给研发流程；未运行测试不能声称功能验证通过。
4. 只创建分支时简短返回“已从本次 fetched main 创建并切换到 <branch>”，说明未提交/推送和仍在本地的改动。原分支、main、备份和原 worktree 都保留。任务重复调用已记录分支时只核验复用，不把它重置到最新 main。

此规范由 Agent 调用 Git 执行；inspect_repo.py 仍是只读检查器，不自动 fetch/建分支。测试使用隔离本地裸仓库作为远端，不触碰用户真实远端。
