---
title: 开始记录
date: 2026-11-29 15:00:00
categories:
  - 站点
tags:
  - 随笔
---

这个博客用来存放我的学习笔记。

<!-- more -->

## 为什么写博客

读过的内容如果不写下来，过两周就只剩"好像见过"。写笔记的好处是：

1. **强迫自己讲清楚**——讲不清的地方，就是没懂的地方；
2. **留下时间线**——半年后回看，能看出自己关注点的变化；
3. **可以搜索**——侧栏的搜索框会索引全部文章正文。

## 怎么加一篇新文章

在博客目录下执行：

```bash
npx hexo new "文章标题"
```

会在 `source/_posts/` 下生成一个带好 front-matter 的 Markdown 文件，直接写正文即可。写完后本地预览：

```bash
npx hexo server      # 打开 http://localhost:4000
```

预览满意后再发布：

```bash
npx hexo clean && npx hexo generate && npx hexo deploy
```

## 分类与标签

- **分类（categories）**：有层级、一篇文章通常归一个，会出现在侧栏和 URL 里；
- **标签（tags）**：平铺、可以多个，适合横向索引。

两者都写在文件开头的 front-matter 里。
