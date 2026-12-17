# Wukong72Spec · 七十二变

**先搞清原版做了什么，再按目标平台交付真实功能。** 有原版应用或源码时，先走通用户任务并核对 SDK 与接口。缺源码也可以从需求和 Figma 开始。产品负责人决定范围、风格、逐页稿和开工条件。执行人负责查资料、提出建议、实施、测试和修复。流程在 Verify 给出可复验结论后结束。

## 探索时先看产品和代码

| 原版功能 | 必须保留 | 可以调整 |
|---|---|---|
| 搜索 | 查询条件、历史去重与上限、分页和失败重试 | 入口、结果布局、状态管理和缓存实现 |
| 播放 | 真实播放源和授权、集数与进度语义、失败和恢复 | 控件造型、播放器封装和生命周期管理结构 |
| 收藏 | 账号与来源隔离、服务同步、失败回滚 | 导航位置、反馈动画、数据层拆分 |

这是分析示例。项目以实际产品定义为准。按[探索规则](core/explore.md)把证据、差异边界和实测方法写到同一份提案。原版 SDK 默认保留，跨端替换需列出兼容性、授权和影响后再决定。需要联网的功能不能用离线预览验收。

## 选完风格以后

- **“按 06 开始还原应用”**　直接创建或继续独立应用工程，用实际构建和运行结果验收。
- **“选 06，先看设计稿”**　输出画板总览。每个页面、弹层、空态和错误态都能独立查看，按编号提修改。
- **“只做设计”**　确认逐页稿后结束。已有工程目标时，设计成果仅作为开发依据。

## 在 Codex 里安装与调用

Codex 负责读资料和工作，Python 3.9+ 标准库负责记录进度、保存版本和核对证据。无需运行后台服务。每份项目的进度只写在该项目内。

### 从 GitHub 安装

把下面一行发给 Codex。每人安装一次，就可以在不同项目里调用。

> 请将 https://github.com/Girlsmile/Wukong72Spec.git 克隆到 ~/.agents/skills/wukong72spec，确认根目录的 SKILL.md 和模板齐全。若目录已存在，先检查来源和本地修改，不要覆盖。只安装，不启动项目。

也可直接在 macOS 或 Linux 终端执行。

```sh
git clone https://github.com/Girlsmile/Wukong72Spec.git "$HOME/.agents/skills/wukong72spec"
```

通过 Git 安装后，用以下命令更新。

```sh
git -C "$HOME/.agents/skills/wukong72spec" pull --ff-only
```

如果只想在一个项目里使用，把上述路径换成该项目根目录下的 `.agents/skills/wukong72spec`。同一项目选择一种安装方式即可。参见 [Codex 官方 Skill 说明](https://developers.openai.com/codex/skills/)。

### 使用 Codex 内置安装器

与 Git 安装二选一。在 Codex 中要求 `$skill-installer` 安装仓库 Girlsmile/Wukong72Spec，明确指定分支 master、路径 . 和名称 wukong72spec。安装脚本也可直接运行。

```sh
python3 "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-installer/scripts/install-skill-from-github.py" --repo Girlsmile/Wukong72Spec --ref master --path . --name wukong72spec
```

安装器下载的副本没有 Git 历史，更新前先保留旧副本及本地修改，再重新安装。看到同名技能时不要重复安装。

### 离线安装和手册

下载 [Skill 安装包](https://github.com/Girlsmile/Wukong72Spec/raw/refs/heads/master/Wukong72Spec-skill.zip)，解压后将整个 `wukong72spec` 文件夹放到 `~/.agents/skills/` 下。安装后应能找到 `~/.agents/skills/wukong72spec/SKILL.md`。离线安装的副本需另行下载新版更新。

需要转发给团队时，可下载[离线手册](https://github.com/Girlsmile/Wukong72Spec/raw/refs/heads/master/团队执行手册-文档版.zip)，解压后打开 `团队执行手册.html`。

### 调用

打开项目，在输入框键入 `$wukong72spec` 选择「Wukong72Spec」。如果没有出现，检查目录是否多套了一层，再重启 Codex。

| 用途 | 发给 Codex 的话 |
|---|---|
| 检查安装 | `$wukong72spec 只介绍流程和需要的材料，不创建文件。` |
| 启动 | `$wukong72spec 需求文档是【本地路径或飞书链接】，Figma 原稿是【链接】。先给我产品定义，等我确认。` |
| 查进度 | `$wukong72spec 查看当前项目进度，列出已有产物和下一步。` |
| 续做 | `$wukong72spec 继续当前项目，沿用上一版确认结果。` |

读取 Figma 需要使用者连接 Figma MCP 并有原稿权限。使用飞书文档时，还需配置并授权飞书 CLI。安装包不含账号授权，也不包含其他项目的进度。换人时请一并交接项目中的 `openspec/changes/<变更名>/` 和引用的文件。

## 验证安装与交接

将 examples/handoff 复制到技能目录外，在副本里发送 `$wukong72spec 继续`。应从“已暂停”恢复到 Design 待确认，保留 v01 和 v02 的区别，不能开始开发。换个会话发送 `$wukong72spec 到哪了` 应看到同一状态。使用 [流程命令](core/commands.md) 可独立检查状态与快照。

在仓库根运行 `python3 -m unittest discover -s tests -v` 可执行离线回归。离线 Skill 包只含运行所需脚本、规则和样例。维护者安装 markdown-it-py 4.3.0 后运行 `python3 tools/package.py`，即可从仓库根目录同步生成手册和两个离线包。

## 选择入口

- **第一次做**　打开[启动说明](START.md)，可从原版源码开始，也可附上需求文档和 Figma 链接。执行人自动建进度记录并进入 Explore。缺原稿只存草稿，补齐后再确认。
- **已经做过**　给出项目目录或该变更的 progress.md，接手人先核对有效版本，再从中断位置继续。
- **想看下一步怎么走**　查看[节点流转表](core/flow.md)、[进度模板](templates/change/progress.md)与[完整演练](examples/flow.md)。

每次从一个节点进入下一个节点，执行人先留存产物和决定，再更新进度。所有项目文件保存在各自工作区，手册与空模板可反复使用。

## 哪些事要人决定

| 流程 | 执行人先准备 | 人只决定这一件事 | 下一步 |
|---|---|---|---|
| [Explore](core/explore.md) | 一份产品定义，附原稿、功能表、关键冲突及建议 | ① 做什么，哪些不做 | 确认范围后出风格 |
| [Style](core/style.md) | 同一任务的十套效果图与取舍 | ② 选哪套方向 | 按选中方向做完整原型 |
| [Design](core/design.md) | 离线画板总览、独立页面与状态说明 | ③ 哪版交互与视觉作为开发基准 | 核验最影响实现的风险 |
| [Develop](core/develop.md) | 平台建议、关键试样、实际差异及替代方案 | ④ 按什么条件开始开发 | 执行人拆任务并完成实现 |
| [Verify](core/verify.md) | 可体验版本、对照图、测试结论与独立重复度报告 | 有影响范围或体验的取舍才找人 | 给出结论，报告问题和限制 |

**一次决定只问一次。** “这版可以，先验证字体”只确认了稿件和试样。“验证通过就直接做”允许合并第③和第④次决定。已有明确指示继续沿用。需要用户决定时，给出推荐方案和差异，不把内部检查表交给用户填写。

## 新项目如何选技术栈

首次启动不要求提供代码。到 Develop，优先依据本次目标和已授权工程的实际运行入口、依赖与构建方式选择。若目标不明且会改变成本或交付形态，把建议合并进开工决定。只有设计需求时停在 Design。

| 候选 | 首先核对 | 适配说明 |
|---|---|---|
| iOS 原生 | Swift 或 Objective-C 业务入口与 Xcode 应用目标 | [iOS](adapters/ios.md) |
| Android 原生 | 应用模块、Manifest 入口与 Kotlin 或 Java 业务实现 | [Android](adapters/android.md) |
| Flutter | 依赖 Flutter SDK 的 pubspec.yaml 和 Dart 入口 | [Flutter](adapters/flutter.md) |
| React Native 或 Expo | react-native 或 expo 依赖及运行时注册入口 | [React Native](adapters/react-native.md) |
| uni-app | DCloud 依赖或工程结构、pages.json 和实际发布端 | [uni-app](adapters/uniapp.md) |
| Web / H5 | 浏览器入口、路由、构建脚本和实际部署方式 | [Web](adapters/web.md) |
| 混合或新技术栈 | 跟随用户路径定位宿主与业务模块 | [适配规则与扩展](adapters/README.md) |

## 如何使用 OpenSpec 文档

采用 [OpenSpec 的变更组织方式](https://github.com/Fission-AI/OpenSpec) 和 [spec-driven 格式](https://github.com/Fission-AI/OpenSpec/blob/main/schemas/spec-driven/schema.yaml)。五个阶段、四项决定、验收顺序属于本团队的流程。已有 OpenSpec 项目沿用其规格目录。纯文档协作直接使用 Markdown。无需先安装工具。

- **core/** 只写跨平台的工作方法。阅读当前阶段即可。
- **adapters/** 只写技术差异，按实际目标加载。默认不同时执行六份。
- **templates/** 提供一套[可复制的工作文档](templates/README.md)。提案、行为规格、技术设计和任务按 OpenSpec 组织。确认与证据是团队附加记录。
- **examples/** 用[离开编辑页后恢复草稿](examples/README.md)示范一次变更。没有客户数据或应用代码。

新产品从两份资料开始。已有产品只读取受影响的当前规格、相关在途变更与最近决定。未改变视觉方向的迭代沿用已确认风格。接手人从第一项未完成工作继续，避免要求用户重新描述背景。
