---
title: Anthropic Agent Memory 学习记录
date: 2026-11-29 23:42:28
categories:
  - 论文阅读
tags:
  - Agent
  - Memory
  - 论文阅读
---

最近阅读了Anthropic关于 agent memory 的文章，很有启发。文章有一个观点是： 

**Memory can be a prediction about what the future need 。**

那让我们一起看看文章是怎么设计的 agent memory ~ 

文章的核心架构是四层记忆 + 一个离线整理器 dreaming

<!-- more -->

## 1、**agent memory 是一个四层层级结构**：

① 原始日志（transcripts）→ ② 笔记（notes）→ ③ 表示（wiki）→ ④ 预加载上下文（injected context）。

| 层                        | 什么时候写           | 优点                              | 典型失败模式                             |
| ------------------------- | -------------------- | --------------------------------- | ---------------------------------------- |
| ① transcripts             | 全程                 | 无信息损失，可当 **ground truth** | 太长，检索难；不主动读就等于没有         |
| ② memory notes            | 会话中（也可离线补） | 便宜、即时可用                    | **一开始就记错**；环境变了会**过期**     |
| ③ representations（wiki） | 离线、多轮           | 有地图，能顺着链接找              | 可能越长越大，**比原文还长**；维护成本高 |
| ④ injected context        | 每轮开头             | 不用搜就能用                      | **占 token**；错误信息会被带进每一个会话 |

```mermaid
flowchart BT
    T["① transcripts<br/>可检索的原始事件日志<br/>（全部对话、工具输出）"]
    N["② memory notes<br/>Claude 自己写的显著观察<br/>（事实、规则、计划）"]
    W["③ memory representations<br/>wiki：页面与页面之间的链接"]
    I["④ injected context<br/>每次会话开头自动加载的提示词"]

    T --> N
    N --> W
    W --> I

    D(("dreaming<br/>离线整理"))
    D -.->|"对照原文纠错"| N
    D -.->|"建页面、连链接"| W
    D -.->|"上浮最重要的几条"| I
    D -.->|"回读原始记录"| T

    style D fill:#ffe6cc,stroke:#d79b00
    style I fill:#d5e8d4,stroke:#82b366
```

**一次会话的完整时序：**

```mermaid
sequenceDiagram
    autonumber
    participant H as Harness（外部程序）
    participant M as 记忆存储（磁盘/数据库）
    participant C as Claude

    H->>M: 取出 injected context
    H->>C: 注入injected context + 当前任务
    loop 干活过程中
        C->>M: 按需搜索 transcripts
        C->>M: 读 memory notes
        C->>C: 推理 / 执行
        C->>M: 写新笔记（可能写错，也可能过期）
    end
    Note over C,M: 会话结束，记忆留在存储里
    H->>M: 【离线】dreaming：对照 transcript 校对、合并、建 wiki
    M-->>H: 决定下一轮预加载什么
```

## 2、**dreaming**

类比人脑中的记忆：海马体在当下快速捕获经历，只有一部分会被巩固进新皮层；巩固大量发生在**睡眠和静息**时。Anthropic 把离线整理称为 **dreaming**。

dreaming 以 ① 为真相来源，通过以下五个动作**重构 ②③④**。

（1）纠错 —— 改 ② notes

拿笔记notes去**对照原始日志**（transcript），发现记错了就改写notes

**错误记忆比没有记忆更危险**。没有记忆的 agent 会重新探索；有错误记忆的 agent 会自信地走错，而且因为工具看不到异常，它连纠错的信号都没有。所以transcript 是记忆的ground truth，供离线校验

（2）建表示 —— 新建或扩充 ③ wiki

记忆变多之后，更难找到它们，所以需要一个索引层。让 Claude 写 **wiki**——每个主题一页，页与页之间加链接，形成可遍历的网络。需要综合多份文档、需要判断或计算的题，wiki 提升明显；单文档可检索的题，不需要使用wiki 。

（3）上浮 —— 决定 ④ injected context 的内容

dreaming 把某些笔记提升到记忆层级的最顶端，由 harness 在每个会话开头**预加载**进上下文；同时把细节**往下搬**。

但**注入的记忆要占 token**；**错误的笔记会被带进每一个会话**；**加载了不一定会遵守**。所以顶层必须**保持很小**，Claude Code 的 auto memory的设计是：每个会话不加载全文，只加载 `MEMORY.md` 的**前 200 行或前 25 KB**（这个头部充当**索引**：告诉 Claude"你知道什么、在哪能找到"）。

（4）定向 —— **改生成记忆的规则**

它作用在**指令**上，改一次，影响以后所有写入；这条指令可以让**模型自己从失败里推出来**。

（5）补漏 —— 维护已有 ③ wiki 

记忆整理需要持续维护。跨会话找共性、修补wiki，修断链、补缺页，但维护需要持续消耗算力，所以要**按变化概率或访问频率来安排 dreaming 的节奏**。

---

此外，② notes 不是只靠 dreaming 写：

笔记在**会话进行中**就会写，dreaming 只是**事后补写/改写**。

- 在线写：抓住当下显著性、立即可用，但**抢主任务注意力**
- 离线写（dreaming）：不打扰主任务，但**产出不能立刻用**

## 3、最后一些实验说明：

对强模型来说，更好的做法是**告诉它记忆是干什么用的**，不能强制要求他**怎么用记忆**。

不该记**可重新观测的状态**（过期、要维护）。

只记屏幕/原文里读不到的东西、**只能靠推理得到的知识**。

**wiki 和搜索**是一起是有有效的。

## 4、我的思考

**ground truth未必合理。** 原文说拿笔记对照 transcript 校验。但 transcript 记录的是**说过什么**，不是**事实是什么**。一个案例里，transcript 里本身就躺着那份被摘要坏的表格——对着它校验，只会把错误固化成已验证。 所以校验必须区分两级：**一致性校验**（和日志是否一致）与**正确性校验**（和外部世界是否一致，需要工具/测试/人工）。

## 5.  Anthropic 其他文章

后续我还会再看看它的其他文章：

```mermaid
flowchart TD
    A["《The components of agent memory》<br/>记忆的四层结构与 dreaming"] --> B["《Scaling Managed Agents<br/>with stable interfaces》<br/>session 作为上下文之外的持久对象"]
    A --> C["《Effective context engineering<br/>for AI agents》<br/>上下文怎么组织"]
    A --> D["《Effective harnesses for<br/>long-running agents》<br/>长任务怎么不崩"]
    B --> E["落地形态：<br/>memory 目录 + getEvents() + compaction"]
    C --> E
    D --> E
```



**原文链接**：https://www.anthropic.com/research/components-of-agent-memory
