---
title: Anthropic 关于 always-on agent的分析
date: 2026-12-06 22:48:00
categories:
  - 学习笔记
tags:
  - Agent
  - Anthropic
  - 架构设计
---

最近阅读了 Anthropic 关于 always-on agent 的文章。

https://claude.com/resources/articles/building-always-on-agents

<!-- more -->

## 一、背景

**always-on 是对用户体验的描述**。真实情况下，agent 绝大部分时间在休眠，周期性醒来干活。

- **Run（运行）**：agent 收到一个**事件**（**用户发送的消息/外部系统推送的通知/定时任务/后台任务**） → 完成任务 → 保存这次发生了什么 → 继续休眠。
- **Session（会话）**：一次 run 运行在 session 之内，session 就是消息与工具调用的完整记录。

always-on agent（常驻 agent）的内层循环逻辑和其他 agent 一样，还是 ReAct。**区别在外围架构**：什么时候唤醒、工作成果怎么送到用户手上。

## 二、组成部分

常驻 agent 的组成部分：**Event inbox** 事件收件箱、**Timers** 定时器、**Memory** 记忆、**Permissions** 权限、**Outbox** 发件箱。

### 1. Event inbox 事件收件箱

普通 agent 只在用户发消息时运行；常驻 agent 会被 webhook、定时任务、后台作业等事件触发。如果每个事件源直接调用 agent，会出问题：两个事件同时到达会启动互相竞争的 run；进程崩了事件就直接丢了。

正确做法是**所有事件源都往收件箱投递，由 worker（一个消费者）取**。最简版本三件套：

- 一份**持久化事件列表**（数据库表）；
- 一个 **handler**（HTTP 端点），负责把事件写进表；
- 一个 **worker**（后台服务），负责从表里读。

事件要记录状态，并可依据来源的唯一 ID **去重**。关系型数据库很合适，每个事件追加一行。每个用户一个收件箱。

运行逻辑：handler 写事件并唤醒 worker → worker 读取待处理事件、启动 run → 延续先前工作的事件（比如用户回复）**恢复已有 session**，其余**开新 session** → 把事件交给 agent 循环、等 run 结束、标记完成。

原文列的 best practices：

- **handler 要快速确认**。webhook 提供方会把慢响应当失败。handler 可以做轻量检查，但更深的校验（例如提示注入检测）应放到 run 里做。
- **收件箱必须是唯一事实来源**。worker 被唤醒后先拉最新事件；这样 worker 中途死掉，新 worker 能拿到同一事件重试。
- **同一收件箱同一时刻只能有一个活跃 worker**，避免两份 run 重复干活或互相覆盖。run 进行中来了新事件，有三种策略：推到下一轮、并入当前这轮、或中断重启。
- **worker 要批量合并待处理事件**。用户连发几条消息时合成一次 run，只回复一次。

![事件收件箱：所有事件先排队，再由一个 worker 统一取走](/images/notes/anthropic-always-on-agent/inbox.png)

### 2. Timers 定时器

定时器分两类：

- **Follow-up（跟进）**：agent 给自己设的截止时间，比如过一会儿去看看对方回没回。
- **Schedule（日程）**：按已知节奏重复的任务，比如每天的简报。

定时器放在**自己独立的持久化存储**里（另一张表）。follow-up 和 schedule 结构相近，可以放在同一张表里，但 schedule 还要记录重复规则。

定时器**不会自己启动 run**，而是由调度器（后台服务）按固定间隔轮询，每轮做三件事：扫描存储，找出到期项；按类别更新——follow-up 标记完成，schedule 把到期时间推到下一次；往收件箱加一条事件，唤醒 worker。

### 3. Memory 记忆

常驻 agent 跑在很多互不相连的 run 上，连续性全靠记忆。和收件箱、定时器一样，**记忆要有独立的存储**。Anthropic 自家产品存储记忆的思路都是一个文件目录；对常驻 agent 而言，这个目录要映射到数据库，记忆才能活得比 worker 长。

一条判断准则：**只存 agent 无法再查回来的东西**。如果某信息已经在别的系统里就存一个**指针**。

记忆分四类：

- **用户指令（user instructions）**：用户对 agent 行为的任何要求，单独一个文件，**每次 run 开头都加载**。用户不可能一直在线指挥，指令必须跨 run 生效。
- **用户笔记（user notes）**：agent 学到的关于用户的事——角色、偏好、纠正过的错误。可以先用一个文件，笔记多了拆成多个小文件；拆开后 run 开头只加载**索引**，需要细节时再按需读取。
- **历史消息（past messages）**：记住已经跟用户说过什么，避免重复。可以单独存一个文件每次加载，也可以让 worker 载入最近几条对话。
- **任务进度（task progress）**：每个进行中的任务一份进度文件，记录做了什么、还剩什么；下一个 run 读它就能接着干。同样采取索引 + 按需加载。

原文还提到 **dreaming**：回顾历史 session 来整理记忆，替换过时条目、发现只有跨多次 run 才显现的规律（详见上一篇文章）。

**上下文窗口**：每次 run 开始前，agent 要加载系统提示、工具定义、记忆文件，这份固定开销**每轮都要付**，所以要保持精简，并用 prompt caching 降成本。新 session 只带固定开销 + 触发它的事件；已有 session 则把之前所有消息和工具调用带回来。session 过长时，要么**压缩旧消息**，要么**开新 session**——两条路都会丢细节，所以任何必须留存的东西都要在过程中写进记忆。

### 4. Permissions 权限

一次 run **持有用户的访问权限**，且按设计是无人值守地行动。面对每个工具调用，agent 要决定：自己干、拦下、还是等人批。组件与其他 agent 相同：

- **凭据存储（credential store）**：常驻 agent 往往需要密码、访问令牌这类敏感凭据才有用。推荐模式是在 agent 环境之外放一个**代理**，由代理给出站请求注入凭据——agent 发出去的请求本身不含凭据。
- **Auto mode（自动模式）**：常驻 agent 不能事事等用户。Claude Code 的 [auto mode](https://www.anthropic.com/research/claude-code-auto-mode) 用**分类器审查高风险动作**，拦下被判为危险的操作，迫使模型找更安全的路径；但**最重要的决策仍需用户复核**。
- **延迟工具调用（deferred tool calls）**：Claude Code 里 hook 可以推迟一次工具调用，等待用户补充输入。常驻 agent 同理：需要澄清或批准时，**run 就地结束、session 保存在"调用进行到一半"的状态**；请求以交互卡片呈现给用户，用户的回答**作为新事件进入收件箱**，触发一次新 run，恢复那个被保存的 session 并把输入接上。等待期间 worker 可以去处理别的事件，agent 不会被堵住。

### 5. Outbox 发件箱

普通 agent 是边生成边流式输出，用户能看到推理、调工具、写答案的全过程。常驻 agent 大部分工作在后台完成，用户拿到的应该是**结果 + 少量关键信息**。

一次 run 有三种收尾方式：

1. 往发件箱发一条消息；
2. 判断无需发送；
3. 用延迟工具调用请求权限或补充信息。

多数常驻 agent 用一个 **"send" 工具**直接投递就够了；只有当你需要**控制发送节奏**或**容错重试**时，才需要正式的发件箱。发件箱是独立的出站消息表，与收件箱对称；对应地有一个 **dispatcher**（对称于 worker），读取待发消息、决定发什么、送给用户。延迟调用的请求可以走发件箱，也可以直接在你自己的界面里展示。

![发件箱：run 的三种收尾方式与消息投递链路](/images/notes/anthropic-always-on-agent/outbox.png)

## 三、总结

总结如何串成一个循环：

每次 run 都始于收件箱里的一个事件 → worker 取到事件，在新 session 或既有 session 中唤醒 agent → agent 读记忆获得基线，在权限范围内行动，再把学到的东西写回记忆 → run 结束，往发件箱推一行 → dispatcher 把消息送达用户。

![五个原语拼成的闭环](/images/notes/anthropic-always-on-agent/loop.png)
