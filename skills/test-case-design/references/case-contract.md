# 用例数据契约与前置交接

## 输入与交接

设计用例必须有本次任务的 PRD，技术方案可选。优先用用户指定的材料，然后依次查本次交接、`pipeline.json` 和任务目录内唯一符合约定名称的文件。缺 PRD 或无法读取时，问用户是否要先补文档，等到回复再继续。不要用模板或技能示例代替。

同仓库共享工具：`../product-development/scripts/pipeline.py resolve --only-prd --task-dir <任务目录>`。无共享工具时仍可人工核验相同范围和版本，不强制安装开发技能。文档读全才推导用例，路径或摘要不证明业务准确。

如果 PRD 同时有 JSON 和 HTML 两版，先确定以哪一份为准，记录该文件的实际摘要。写完用例后用 `register --role test_cases` 绑定这个版本。PRD 变了，旧绑定就失效，要重新评估用例。只根据新 PRD 重写用例时，不必等技术方案更新；进入开发时仍要核对方案。

## 套件根对象

标准 UTF-8 JSON，不含重复键、NaN、注释或尾逗号：

- `title`：非空标题。
- `status`：`探索草稿`、`待评审`、`已确认`；沿用实际确认范围，不冒充用例已执行。
- `prd`：含 `path`（任务内相对路径，不含 URL、绝对路径或上级跳转）、`sha256`（实际 64 位十六进制摘要）、`status`（上述文档状态）。
- `requirements`：非空数组，各项 `id`（REQ- 至少三位数字）、`title`、`status`（已确认/建议/待确认）、`source`（文件/原句/章节定位的非空说明）。
- `conditions`：非空数组，各项 `id`（AC- 至少三位数字）、`req_id`、`text`、`status`（已确认/建议/待确认）、`source`；原始验收编号非本格式时在 source 记录并用 AC 作为映射键。
- `cases`：非空数组，字段见下文。
- `coverage_gaps`：数组，可以为空；各项 `condition_id`、`reason`、`needed_input`。
- `type_notes`：非空数组，各项 `type`、`applicability`（适用/不适用/待确认）、`reason`；涵盖所有内置类型。

## 单条用例

- `id`：TC- 至少三位数字，全局唯一。
- `title`：具体目标。
- `type`：functional、boundary、negative、permission、security、api、state、compatibility、accessibility、performance、reliability、regression、acceptance。
- `level`：unit、integration、system、acceptance。
- `method`：scenario、equivalence、boundary_value、decision_table、state_transition、pairwise、error_guessing。
- `priority`：P0/P1/P2，`priority_reason` 必填。
- `req_ids`、`condition_ids`：非空引用数组，条件所属需求必须包含在 req_ids 中；不可引用不存在或不相关编号。
- `definition_status`：已确认/建议/待确认。任何引用的需求或条件是待确认时用例必须待确认；已确认用例只能引用已确认依据。
- `execution_status`：仅允许“未执行”。运行结果属于后续报告，不在生成阶段填 passed。
- `preconditions`、`data`、`assertions`：非空字符串数组。
- `steps`：非空数组，各项 `action` 和 `expected` 都是非空字符串；expected 写可观察结果。
- `cleanup`：非空说明，未改数据也说明无需清理及原因。
- `automation`：可自动化/需人工/待评估，`automation_reason` 非空。

数据或预期结果还没定，就把 `definition_status` 标为“待确认”。脚本不能从文字中找出所有缺口，只要还有未确认的需求、条件、用例或未解决的覆盖缺口，就不能把整套用例标为“已确认”。

## 覆盖口径

每条 AC 条件必须关联至少一个 TC 或覆盖缺口；同条件可以同时存在候选用例与缺口，说明差距。每个 REQ 至少有一个 AC。type_notes 的适用类型应有用例；不适用类型不能塞入用例。待确认类型对应的用例必须待确认。

统计按明细计算：用例总数、各类型数量、可执行定义映射（已确认用例）、候选/待确认映射和缺口，不得把 TC 非空或结构通过称为全覆盖。

## 脚本与交付

`cases.py check` 返回 passed、errors、summary；0 为结构通过，1 为不合格，2 为读写/参数错误。它不读取产品、不执行测试，仍须人工校验预期与 PRD 等价。

`cases.py render` 先校验再输出 Markdown 文档；默认拒绝覆盖，`--force` 仅用于更新本次产物。自由文本不执行 HTML、链接或代码，Markdown 转义，按独立字段组织，避免超宽表格；未知规则在正文可见。

实际用例 JSON 与 Markdown 放同任务目录（默认 outputs 内），任务材料不随公开源码提交。用户另要在线文档或特定格式时使用宿主能力，不声称脚本自带转换。

交付时附上 PRD 依据、各测试类型是否适用及原因、每条用例的完整字段、需求和条件的对应关系，以及未覆盖的部分。写明尚未执行测试；只给目录或几条例子还不够。
