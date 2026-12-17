# 流程命令

始终从产品项目根目录运行。下表中的 WK 代表 `python3 "/安装路径/wukong72spec/scripts/wukong.py"`，reader 是本次变更名。所有命令行文件参数相对项目根目录，记录里的引用相对该变更目录。一次只让一个执行者修改同一份记录。找不到 Python、命令失败或无法回读时，说明未写入的部分，保留原记录。

| 目的 | 命令示意 |
|---|---|
| 列出变更或只读查询 | `WK status` 或 `WK status reader` |
| 首次启动 | `WK init reader --target android --stack native --goal "复原应用的真实功能" --doc "需求.md" --figma "https://www.figma.com/design/ABC/Reader?node-id=1-2"` |
| 只有源码时先整理有出处的本地需求，缺原稿也能建档 | `WK init reader --doc "原版分析.md" --target android --target ios --stack flutter` |
| 在原变更中补录链接和已核验原稿 | `WK snapshot reader --figma "https://www.figma.com/design/ABC/Reader" --preview "材料/原稿.png"`。只有授权导出图时省略 --figma，在 source-notes.md 记录出处 |
| 暂停、恢复 | `WK pause reader`、`WK resume reader`。重复执行不会重复改写 |
| 无法推进 | `WK block reader --reason "说明缺少什么及恢复动作"` |
| 存入未取得原稿的行为草稿 | `WK snapshot reader --blocked "请补原稿权限或节点导出图"` |
| 保存已核实原稿的产品定义 | `WK snapshot reader --preview "材料/原稿.png"` |
| 核对快照、能力、编号及决定引用 | `WK validate reader` |
| 接受本次明确决定 | `WK advance reader --version explore/v02 --decision "用户实际原话"` |
| 其他阶段保存候选 | `WK snapshot reader --dir "材料/本次输出"` |
| 提请回退 | `WK rollback reader --version design/v01 --reason "用户要求重新采用第一版"` |

## 记录真实交付目标

用 --target 记录每个约定运行端，如 ios、android、web、h5、mp-weixin、desktop，其他端使用小写英文短名。多个端分别传入，例如 `--target ios --target android --stack flutter`。app 和 product 用于暂未确定具体端的情况，design 仅表示只交设计。--stack 取 auto、native、flutter、react-native、expo、uni-app、web 或 custom。技术栈未定或各端不同时选 auto，构建时在各自的 run.json 写明。按现有工程判断，不能凭框架名称假设交付双端。

明确按选中风格直接开工时，用 `WK advance reader --version style/v01 --decision "用户实际原话" --direct`。兼容旧写法 --start-app。只选方向时不带此参数。已选方案且尚未出稿时仍可按同一版本和新授权直接开工。目标端或技术栈未定，可在确认风格、画板或试样时再指定。真实产品不能用 --design-only 提前结束。

### 实际运行证据

单端在 build 本次材料根目录放 run.json、run.log、launch.png（也支持 JPEG 和 WebP）。多端按 runs/ios/、runs/android/ 等目录分别保存这三项，共用一份 build.md。每份 run.json 都写实际 target、stack、mode、project、entry 和 launch。mode 在 web 或 h5 时为 web，其他端为 app。launch 写实际启动方法。project 和 entry 均相对产品根目录，不能指向设计快照。

| 技术栈 | project | entry |
|---|---|---|
| native | iOS 的 .xcworkspace 或 .xcodeproj，Android 的 Gradle 入口 | 原生项目由构建目标定位 |
| flutter | pubspec.yaml | 实际 Dart 主入口 |
| react-native / expo | 有对应运行依赖的 package.json | 实际 JS 或 TS 注册入口、路由文件 |
| uni-app | 与 manifest.json 同目录的 pages.json | 实际应用入口或页面 |
| web | package.json 或真实站点文件 | 实际网页、客户端或服务端启动文件 |
| custom | 其他工程配置文件 | 真实业务入口 |

结构检查无法证明实际运行。逐端测试，区分真实服务、本地业务、模拟数据和不可用项。Web 产品可以用 HTML 实现，画板总览不能充当产品。

### 按原版功能验收

新项目在 proposal.md 内按[八列表模板](../templates/change/proposal.md)填写“功能复原与差异”。同一编号的功能约束、实现和证据要一致。Verify 的 result.json 除原有字段，还要有 features 对象。每个目标端下列出所有确认的功能编号，例如以下片段。

```json
{"features":{"android":{"F01":{"mode":"sdk","status":"pass","evidence":"android/F01.md"}}}}
```

单一来源的 evidence 是相对本次验证目录的实测文件。多种来源用加号连接，按来源分别引用独立实测文件。例如扫码查货的 F01 同时验证 SDK 回调和接口查询。

```json
{"features":{"android":{"F01":{"mode":"sdk + service","status":"pass","evidence":{"sdk":"android/scan.md","service":"android/query.md"}}}}}
```

写明原版依据、真实环境、关键动作、实际结果和对应日志或画面。mode 必须和已确认提案一致。excluded 需要排除项的反向验证。pending、模拟数据、未测或受阻不得填通过，使用 block 或受阻快照保留现有材料。旧版没有复原表时保留原记录，补做差异分析和实测，不能把旧结论当成真实功能已通过。

## 快照前先准备

Explore 在 `openspec/changes/reader/` 内直接创建三个工作文件。不要自己创建版本目录。需求读不到时用 block。原稿未读到但已读需求时，仍要写完可确定的内容并使用受阻快照。

1. `source-notes.md` 写需求标题、位置、读取范围、版本、节点与原稿证据或受阻原因。用永久链接，不能带登录参数。已核验的预览使用工作区内真实 PNG、JPEG 或 WebP。
2. `proposal.md` 用 [提案模板](../templates/change/proposal.md)。在 `## Capabilities` 下按每行 **减号、空格、反引号包住的英文短名** 声明能力，如 `` - `bookmarks` ``。功能表从 F01 开始编号。删掉模板占位符。
3. `specs/bookmarks/spec.md` 用[场景模板](../templates/change/specs/capability-name/spec.md)。场景标题中写实际覆盖的功能编号。能力目录集合和提案一致，规格中全部功能编号的并集等于提案中的编号。

每次 snapshot 自动复制到 artifacts 下未使用的版本并登记内容摘要。缺图的快照保持受阻。补图后重新 snapshot，不覆盖上一版。对后续节点，用 --dir 指向只含本次交付材料的独立目录，不得传整个项目、凭据、未授权材料或符号链接。缺关键证据时优先用 block，保留已有材料。

| 节点与目录 | --dir 需包含 | 进入下阶段 |
|---|---|---|
| Style · style/v01 | comparison.md 和十套真实预览图片 | 用 advance 指定 style/v01 与选择原话 |
| Design · design/v01 | 由 [画板生成器](design.md) 输出的总览、boards.json、pages、逐页审阅和离线包 | 确认逐页稿后 advance。仅设计加 --design-only |
| Develop 试样 · trial/v01 | trial.md 及风险对照证据 | 获准开工后 advance 并记录授权原话 |
| Develop 实现 · build/v01 | build.md 与版本、启动和运行证据。另在变更根写 design.md 和 tasks.md | `WK advance reader --version build/v01` |
| Verify · verify/v01 | ui.md、regression.md、quality.md、similarity.md、evidence.md、result.json 及可复核报告 | 同版全部实测达标才用 `WK advance reader --version verify/v01 --passed` |

result.json 从实际报告提取字段。build 对应当前 build/vNN，baseline 是原版版本指纹，ui、regression、quality 的通过值为 pass。total 是新业务代码可比符号总数，exact 和 normalized 是各自命中的位置并集大小，均用整数。脚本校验版本与两项严格小于 5% 的边界，不能代替真实检测。原始材料缺失时不要创建通过记录。

## 恢复、变更和返工

- 先核对 status 显示的生效、候选与授权。恢复暂停后仍处在原决定点。待确认时不自动推进。查询不会更新文件。
- 决定记录写在产品根目录的 产品资料/decisions.md，编号按变更递增。已采纳版本留在历史中。只确认试样时停在开工决定前。旧记录缺快照时只能查询、暂停、恢复和补证据，不能伪造旧版摘要。
- 同一阶段改稿重新 snapshot。回退到旧稿会生成待确认候选，不能静默替换生效稿。回退 Explore 时对照快照复原工作稿，先保留未保存的编辑。已变更的上游需要新稿。Verify 返工用 rollback 指定原 build/vNN 回到实现，重建后按新版本重测。
- 脚本检查的是结构、引用和文件内容是否改变。画面真实性、方案独立性、决定语义、测试真实性需要执行者逐项核实。旧项目的局部调整可沿用原流程，不能用形式文件补齐跳过的步骤。
