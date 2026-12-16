# 示例 · 重新进入编辑器时恢复草稿

以下为虚构的文档示范，不包含真实项目、用户确认或应用测试结果。示范选择 Web 与移动端共用的一条行为，展示如何在不绑定技术栈的情况下写规格。

[看这个项目如何启动、改稿、中断和复测](flow.md)

## 产品只需要看一份定义

> 文档规定「未发送的输入需要保留」，设计稿展示了每次新建时的空编辑页。建议同一用户重新进入同一条记录时恢复本地草稿，新建另一条记录仍显示空白。草稿只保存在本机，成功提交后清除。这次按这个范围做吗？

## 执行人维护哪些文件

| 读什么 | 从中得到什么 |
|---|---|
| [当前规格](openspec/specs/drafts/spec.md) | 已有提交成功清空、失败保留的规则 |
| [产品定义](openspec/changes/restore-draft/proposal.md) | 只增加返回时的恢复能力，不做跨设备同步 |
| [本次行为变化](openspec/changes/restore-draft/specs/drafts/spec.md) | 用可观察的场景说明同一条记录、另一条记录和不同用户的边界 |
| [技术设计](openspec/changes/restore-draft/design.md) | 同一产品行为下，Web 与移动端的实现选择不同 |
| [任务](openspec/changes/restore-draft/tasks.md) | 每一项都附有可复验的完成条件 |
| [验证记录](openspec/changes/restore-draft/evidence.md) | 区分结构校验与业务实测，未执行的条目保留未测 |

这是一次局部调整。假设视觉语言延续旧版，执行人只对比空白态和已恢复态，避免重复组织风格投票。如果是全新产品，仍按十套方向和完整交互稿执行。

## 真实文件交接演练

把 handoff 复制到仓库以外的空目录。里面是一份虚构的旧版暂停记录，含 add-reader 变更、两版 HTML 和相应授权记录。运行 status、resume add-reader，再开新会话查进度。预期生效版仍为 v01，v02 待确认，只恢复状态，不开工。旧记录没有新版快照指纹，不能直接用于批准或发布。

## 可选的结构校验

在解压后的 examples 目录中使用已安装的 OpenSpec 执行以下只读检查。

```sh
openspec status --change restore-draft
openspec validate --all --strict --no-interactive
```

校验结果只涉及当前规格和变更文档。真实应用是否能恢复草稿仍需另行实测。
