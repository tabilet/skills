# Propose

已初始化的项目要加个新功能、把某个候选方向提升一下，或者调整未来方向时，用 **Propose**。它负责
把你要的结果规划出来，实现和验收都不归它管。遇到新的工程评审，请用
[Reconcile](reconcile.md)。项目还没有已初始化的活跃或已退役状态账本，请用
[Init](init.md)。

| 智能体 | 请求 |
|---|---|
| Claude Code plugin | `/memory-bank:memory-bank-propose <requested outcome or candidate direction>` |
| Codex plugin | `$memory-bank:memory-bank-propose <requested outcome or candidate direction>` |
| DSH | `/memory-bank-propose <requested outcome or candidate direction>` |

要规划阶段，可用 `--stages` 提议整体概览，或用 `--stage STG-02` 指定已有阶段。这些是技能
请求中的词语，不是 shell 参数。用自然语言明确提到 `tabilet/stages.md` 或阶段 ID 也可以。例如：

```text
/memory-bank-propose --stages Divide this project into stages.
/memory-bank-propose --stage STG-02 Develop this idea further.
/memory-bank-propose --stage STG-02 Plan its next milestones.
```

后续阶段可以先只有暂定名称和简短意图。补充背景不会安排里程碑；改名称或顺序也不会改 ID。
已初始化的项目不需要重做 Init 就能采用阶段。默认把已获批的活跃工作归入当前阶段。

新阶段获得里程碑之前，方案会包含一次范围审视：列出该阶段要承担的每项保证，并按项目的真实风险给出保留、简化或推迟的建议。
由你决定，一行“no change”也是有效结果。规划还会略去阶段走不到的路径所需的夹具和度量，最终鉴定里程碑则对应到现有测试，而不是重复它们。

项目可以为持久化记录定义保证级别，这样可重建的提示信息就不必承担全套持久性保证。此时 Propose 会在审批请求中列出每条新记录的级别，由你批准；agent 绝不自行指定。

## 纠正规划预设 {#corrective-planning-preset}

对未来执行，`--environment dangerous` 提议 `CORRECTIVE_PLANNING: auto`，sandbox 和 least 提议 `confirm`。
明确的人类策略优先；省略选择器时保留现有明确策略。批准的执行请求可覆盖原目标、授予和限额内的必要修复规划，
包括新修复里程碑。Propose 本身仍需批准完整方案，不启动执行。
详见[常设纠正规划](goal.md#standing-corrective-planning)。

## 会发生什么

Propose 会去读项目里相关的记忆库、代码、测试、待处理工作、候选方向和已退役的 ID。它把哪些是你
自己的决定、哪些是观察到的事实和假设，分得清清楚楚。它只问那些会真正影响结果的问题；给待处理
里程碑加一个清楚的小改动，直接就能得到一份简洁的方案。

审批只走一次，请求里会写明预期结果、负责的里程碑和状态行、验收与计划中的验证、优先级和依赖
关系、下游要改什么，以及要新建或编辑哪些具体文件。如果已有合适的待处理负责项，就直接复用它。
重复的请求不会开出第二行。候选提升得重新判断触发条件、依赖关系和验收，绝不是自动生效的。
功能请求按已批准的优先级和前置条件排序，不套用工程缺陷那套严重性标签。

批准之后，Propose 会再查一遍受影响的文件、工作区改动和活跃、已退役的 ID，然后只落已批准的
规划改动。出现重大变化或 ID 冲突，就得改一版方案再来。当前各行的结果、计数器、本地策略和
冻结历史都保持不动。计划中的行为一直留在里程碑和状态记录里，直到实现把它变成当前事实。

要推迟已获批的待处理工作，需要明确提出阶段范围调整。Propose 会列出准备取消的原始待处理
行、目标阶段以及受影响的依赖。批准后，这些行标为 `[X]`，保留原有身份和撤回原因。今后重新
规划时要给替代工作新的身份；取消不代表交付。正在进行的工作需要另行处理。

方向发生重大变化时，可能按项目现有的触发条件新增一对 `tabilet/evolution/` 文件。如果已批准使用 goal，
也可能顺带刷新已有的 `tabilet/memory-bank/suggested.txt` 这份启动
参考。普通功能或候选提升不会自动做到这两件事。

Propose 最后交出的是一份规划交接，以及明确的验证缺口。要落实已批准的工作，请另外请求
[Next](next.md) 或 [Goal](goal.md)。

## 清理记忆库 {#clean-up-the-memory-bank}

退役只在里程碑关闭之后才会发生。停滞的工作、撤回的工作，以及交付了却没做关闭评审的工作，
都会一直留在活跃区，活跃文件也会越来越大。每次关闭时，项目会列出这些条目，以及超出软性
大小预算的文件。要处理它们，请发起一次清理：

```text
/memory-bank-propose --cleanup
```

Propose 先在不改动任何文件的情况下盘点记忆库，再给出一份编了号的方案。已经定论的条目，
比如已退役 ID 的残留或已修复的发现，不需要新的决定。对每个停滞、撤回或未评审的里程碑，
由你选一个结果：保留；取消并退役；免除关闭评审后把已交付的工作退役；用指定的后继项取代它；
或者把尚未开始的条件里程碑改回候选方向。每一项都要明确答复，例如“1-5 同意，6 保留”。

批准之后，Propose 会重新核对文件，然后用完整记录退役已批准的里程碑，只把点名的未完成行
改成 `[X]`（如果你批准了后继项，则改成注明该后继项的 `[-]`），并把带日期的决策段落原样
移入知识日志。从活跃文件里移出的内容都会保存在历史、知识日志或状态记录里。它保留计数器
和授权，也不提交。如果另一个会话正在运行活跃账本，清理会停下；项目若还没采用这些规则，
会先被引导去用 [Upgrade](upgrade.md)。

v1.5.0 项目请先[迁移项目布局](upgrade.md#migrate-a-v150-project-to-v2)。
如果项目说明还没采用请求变更的流程，接着用
[Upgrade](upgrade.md#upgrade-workflow-rules)。安装 Propose 不会改变现有的项目记录。
