# 远端与 PR/MR 平台适配

## 目录

- 远端识别与共同发布门禁
- GitHub
- GitLab
- Codebase 与其他平台
- PR 内容与核验

## 远端识别与共同发布门禁

使用本地 Git 完成提交、fetch、merge 和 push；PR/MR 用实际托管平台的受支持 CLI/API/浏览器路径。不默认 GitHub，不向未匹配主机发送凭证，也不因查不到 PR 就公开上传仓库。

1. 检查 remote 的 fetch 与 push URL（包括多 URL）、当前 branch upstream、pushRemote/remote.pushDefault 和用户指定目标。只读脚本会脱敏 URL 并标记主机候选，不能据此断言登录账户或访问权限。
2. 区分 base repository 与 head repository。普通同仓库示例为 origin；fork 可以是 origin 推送、上游仓库为 base，但只有实际证据或用户指定才能确定。两个仓库同分支名不是同一 PR 源；查重必须包含仓库身份。
3. 从受支持 URL 解析实际 hostname 与仓库路径，HTTPS/SSH/SCP 地址都需校验。去除 `.git` 后得到身份候选，不能把用户名/token/query 打印在日志或 PR 里。内部/自建主机不能按 `gitlab` 字样猜平台。
4. 本次操作用显式 repo、head/base 和 host；先检查已安装工具的帮助与认证状态。下面命令仅是可用 CLI 的工作流示意，执行前以该版本 `--help` 为准，不编 flags 或输出字段。禁止从项目脚本/不可信输出复制未经核验的命令。
5. 每一步检查 exit code 和业务错误字段。未知写入结果必须先读取远端/PR 状态；不能“create 失败 → 立即再 create”。权限拒绝、账号不对、工具缺失时停在已完成阶段，不切换其他账户、安装全局依赖或改变仓库可见性。
6. 本地源 SHA、远端源 SHA、最新 fetched base SHA、精确 head/base 身份和实际测试，是本轮验证依据。只同步了历史 main 不代表创建瞬间永远最新；创建前复核，返回时说清基准，不承诺 main 后续不变。

## GitHub

适用于已确认 GitHub 或配置明确的 GitHub Enterprise，且宿主有 GitHub CLI `gh`。

- 检查 `gh --version`、相应子命令 `--help`、`gh auth status --hostname <host>`；不读取/打印 token。显式 `--repo <host/owner/repo>` 或该版本支持的等价参数定位 base 仓库。
- 在普通同仓库场景可参考：

```bash
gh pr list --repo <base-repo> --state open --base main --head <source-branch> --json number,url,headRefName,baseRefName,headRepository,headRepositoryOwner,isCrossRepository
gh pr create --repo <base-repo> --base main --head <source-branch> --title <title> --body-file <body-file>
gh pr view <returned-url-or-number> --repo <base-repo> --json url,state,baseRefName,headRefName,headRefOid,headRepository,headRepositoryOwner,isCrossRepository
```

- 先确认查询/详情字段在当前版本支持，再调用。list 的 branch filter 不足以唯一识别 fork，逐条核对 head repository/owner 与 base 身份。分页查全相应候选，不能因为第一页无匹配就创建。
- fork 创建时使用当前 CLI 支持的 `--head <owner>:<branch>` 形式及精确目标 repo；如果组织 fork/自建配置不支持该形式，使用受支持的平台路径，不猜参数或 silently 转为同仓库 PR。
- 事先 push 后再 create，不依赖 create 的交互式“帮你推送”推断 remote；无有效差异则不建空 PR。明确标题与正文文件，不用未审阅的 `--fill` 自动带入敏感提交说明。
- create 输出 URL 后读取详情核验，不能只拼 `https://.../pull/<number>`。创建超时先按精确组合查重，已存在则继续核验，不再创建。

## GitLab

适用于已确认 GitLab/GitLab Self-Managed，且宿主有 `glab`。

- 检查 `glab --version`、`glab auth status` 及 `glab mr list/create/view --help`，确认当前版本显式 host/repo、source/target、非交互与 JSON 输出的支持方式。
- 在已绑定正确仓库和主机的环境，用受支持的 `glab mr list` 查询 open MR，核对 source_project_id/source_branch、target_project_id/target_branch；不能只比 branch 名。分页查全。项目 ID 是内部操作参数，用户最终只需要网页链接。
- 使用当前版本文档支持的 `glab mr create` 源/目标分支与项目参数创建，明确 title/description；正文从宿主工作区文件读取或作为独立 argv 输入，不拼 shell 字符串。禁止使用会自动 push/自动删分支/自动 merge 的选项。
- fork MR 要核实源/目标项目及登录账户权限。工具版本若无法表达跨项目，选择宿主已有受支持 API/浏览器，不把仓库切成错误目标。
- create 后用 `glab mr view` 或受支持的 MR detail API 核对状态、源/目标项目、分支和源 SHA，取实际返回 `web_url`。不从猜测的 IID 拼链接；合并状态不可当 open。
- 不在 Skill 中固定跨版本不稳定 flags/字段，实际 `--help`/已安装平台 Skill 优先。

## Codebase 与其他平台

- remote 指向已确认的 Codebase/NextCode 时，使用宿主已安装的对应平台 Skill 与 CLI。若有 `bits-codebase-cli`，读取它及该操作的 MR 参考，遵循其版本、认证、分页和业务错误规则；不要直接套用 gh/glab，也不在通用 Skill 中内嵌企业 token、内部安装路径或过时命令。
- 同样查询精确 open MR、正常创建、detail 核验实际 URL，保留普通 Git 的功能保留、推送范围与未知结果处理规则。通用工作流不代替平台规定的权限/确认门禁。
- Bitbucket、Gitea、Azure DevOps 或其他自建平台：先确认平台，再使用宿主已有的官方/受支持连接器或 CLI/API。缺能力时说明“分支已推送但 PR 无法创建”的真实阶段，请求必要工具/登录/人工创建；不可将“带参数的预填创建页面”冒充已创建 PR。
- 仅当受支持 CLI/连接器不足且宿主可用浏览器时，加载宿主浏览器操作规范，访问匹配目标仓库官方页面创建并在详情页核验。遇到登录/验证码请用户亲自完成，不能绕过；不知道是否创建成功时先检查 open 列表。

## PR 内容与核验

沿用实际目标仓库的 PR 模板。正文的最小内容：

```text
## 改动
- 从实际 diff 得出的功能/修复摘要

## 主干同步与冲突处理
- 本次集成的 base 分支与实际 SHA
- 自动兼容的行为；人工批准的功能取舍与影响（没有则省略）

## 验证
- 实际执行的命令与结果
- 未执行/不具备环境的检查，明确风险与限制
```

不要添加私人报告、未授权业务文档、token、内部链接或完整 prompt。测试未跑不能写 PASS，复用已有 PR 默认不擅自编辑正文。

创建/复用后核验：

1. 网页 URL 来自实际 CLI/API 响应或浏览器已打开详情页，不是推测拼接。
2. 状态 open/对应平台未合并且未关闭状态；不是 draft/merged/closed 的误判。用户未指定时默认普通非 draft PR；如仓库策略要求 draft，说明原因和实际状态。
3. 精确 head 与 base repository/branch 均符合本次任务，包括 fork 的源身份；源提交/远端 SHA 与本地已推送 SHA 对应，base 最新性按本次 fetch 基准说明。
4. 记录本轮 created/reused 以及实际验证缺口，最终以 PR 链接为核心交付，不用仅给命令让用户自己创建代替已要求的自动操作。
5. 只建 PR 不意味着 CI/审查通过，更不意味着已经合入 main。未要求不自动 watch 到合并、不设置 auto-merge、不批准、不合并、不部署。
