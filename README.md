# 学习笔记博客

Hexo 7 + NexT 8（Pisces 配色）+ 本地搜索插件，静态生成后部署到 GitHub Pages。

- 文章用 Markdown 写，放在 `source/_posts/`
- 配色与排版在 `source/_data/styles.styl`（薄荷青主色，正文 15.5px / 行高 1.92）
- 主题配置在 `_config.next.yml`（与主题源码分离，升级主题不会覆盖）
- 站点配置在 `_config.yml`

## 目录结构

```
my-blog/
├── _config.yml            # 站点配置（标题、URL、permalink、部署）
├── _config.next.yml       # NexT 主题配置
├── scaffolds/             # hexo new 时套用的模板
├── source/
│   ├── _posts/            # ★ 文章都放这里
│   ├── _data/styles.styl  # ★ 自定义配色与排版
│   ├── about/             # 关于页
│   ├── categories/        # 分类页
│   └── tags/              # 标签页
├── themes/next/           # NexT 主题源码（已随仓库提交）
└── public/                # 生成结果（git 忽略）
```

## 日常三件事

### 1. 写一篇新文章

```powershell
cd E:\workplace\py-agent\my-blog
npx hexo new "文章标题"
```

生成 `source/_posts/文章标题.md`，开头已经带好：

```yaml
---
title: 文章标题
date: 2026-11-29 15:00:00
categories:
  - 学习笔记
tags:
  - 
---
```

改掉 `categories` / `tags`，正文写在下面。`<!-- more -->` 之上是首页摘要。

### 2. 本地预览

```powershell
npx hexo server          # http://localhost:4000
```

边写边刷新即可；改样式后需要重新生成才会生效（`Ctrl+C` 后重新 `hexo server`）。

### 3. 发布

**推荐：一键脚本**（构建 + 备份源码 + 部署，全自动）

```powershell
.\publish.cmd                          # 双击也行
.\publish.cmd -m "post: 新文章"         # 自定义提交信息
npm run publish                        # 等价写法
python tools\publish.py --dry-run      # 只构建，不提交不部署
python tools\publish.py --skip-deploy  # 提交源码但不部署
```

脚本会依次做：清理 → 构建 → `git commit` + `git push`（source 分支）→ `hexo deploy`（main 分支）。
遇到 GitHub 连不上会自动在直连和本机代理之间切换。

**手动三步**（等价）：

```powershell
npx hexo clean
npx hexo generate
npx hexo deploy
```

别忘了再补一次 `git add -A; git commit -m "post: xxx"; git push` 备份源码。

## 首次部署准备（只需做一次）

### ① 在 GitHub 建仓库

建一个名为 **`haotw.github.io`** 的仓库（必须是 `<用户名>.github.io` 才会发布到根域名）。

> 如果你的 GitHub 用户名不是 `haotw`，把下面两处一起改掉：
> - `_config.yml` 里 `url:` 和 `deploy.repo:`

### ② 把这个源码仓库推到 GitHub

```powershell
git remote add origin https://github.com/haotw/haotw.github.io.git
git push -u origin source
```

源码放在 `source` 分支，生成好的静态文件由 `hexo deploy` 推到 `main` 分支。

### ③ 打开 Pages

仓库 → Settings → Pages → Source 选 **Deploy from a branch** → 分支选 **main** → 目录 `/ (root)` → Save。

### ④ 配置推送凭据

`hexo deploy` 用 https 推送，需要 **Personal Access Token**（不是登录密码）：

GitHub → Settings → Developer settings → Personal access tokens → 生成一个带 `repo` 权限的 token。
第一次推送时 Git Credential Manager 会弹窗：用户名填 GitHub 用户名，密码填这个 token。

## 把已有笔记搬进来

### 推荐：用导入脚本（自动补 front-matter、搬图片）

```powershell
# 先试运行，只看要做什么，不写文件
python tools\import_note.py D:\notes\某篇笔记.md --category 学习笔记

# 确认无误后真正导入（目录也可以，会导入目录下所有 .md）
python tools\import_note.py D:\notes --category 学习笔记 --tags "Python,Agent" --apply
```

> 脚本放在 `tools/` 而不是 `scripts/`：Hexo 会把站点 `scripts/` 下**所有文件**当 JS 加载，放 Python 进去会报语法错误。

脚本会做三件事：

1. 没有 front-matter 的笔记，用**一级标题**（没有就用文件名）作标题、文件修改时间作日期；
2. 补齐缺失的 `categories` / `tags`；
3. 把正文里引用的**本地相对路径图片**复制到 `source/images/notes/<文章名>/`，并把引用改写成 `/images/notes/<文章名>/xxx.png`（网络图片保持原样）。

导入后重跑 `npx hexo clean; npx hexo generate` 即可看到新文章。

### 手工方式

1. 把 Markdown 复制到 `source/_posts/`；
2. 确保开头有 front-matter（`title` / `date` / `categories` / `tags`），否则会出现在 `uncategorized` 下；
3. 本地图片放到 `source/images/notes/<文章名>/`，正文里写成 `/images/notes/<文章名>/xxx.png`。

## 改配色 / 排版

打开 `source/_data/styles.styl`，改最上面的四个颜色变量即可全局换色：

```css
:root {
  --fresh: #2aa79b;        /* 主色 */
  --fresh-dark: #1f857a;   /* hover */
  --fresh-soft: #eaf7f5;   /* 浅底 */
  --ink: #1f2d3a;          /* 正文墨色 */
}
```

改完执行 `npx hexo clean && npx hexo generate` 重新生成。

## 改首页介绍

首页文章列表最上方的那段自我介绍，内容在 `source/_data/home_intro.yml`：

```yaml
html: |
  <p class="home-intro-greeting">hi，我是 haotw，……</p>
  <p class="home-intro-link-line">这是我的 GitHub 账号：<a class="home-intro-link" href="https://github.com/haotw">github.com/haotw</a></p>
```

这里写的是 HTML，可以直接加链接、加粗。样式在 `source/_data/styles.styl` 的 `.home-intro` 一节。

> 实现方式：`themes/next/layout/index.njk` 里加了一小段钩子，从 `site.data.home_intro` 读取内容。
> 升级 NexT 主题时这段会被覆盖，升级后记得重新加回去（就 `{% block content %}` 下面那 6 行）。

## 常用配置速查

| 想改什么 | 改哪里 |
|---|---|
| 站点标题 / 副标题 / 作者 | `_config.yml` 顶部 |
| 文章 URL 规则 | `_config.yml` 的 `permalink` |
| 首页每页篇数 | `_config.yml` 的 `index_generator.per_page` |
| 侧栏位置 / 宽度 | `_config.next.yml` 的 `sidebar` |
| 暗色模式 | `_config.next.yml` 的 `darkmode` |
| 代码块主题 | `_config.next.yml` 的 `codeblock.theme` |
| 本地搜索 | `_config.next.yml` 的 `local_search`（已开启） |

## 常见问题

**`npm install` 很慢**
本项目已在 `.npmrc` 里把源指向 `https://registry.npmmirror.com`。想换回官方源，删掉该文件或改回 `https://registry.npmjs.org`。

**搜索框搜不到内容**
搜索索引来自 `hexo-generator-searchdb` 生成的 `search.xml`，需要 `hexo generate` 之后才会有。本地 `hexo server` 下也会生成。

**为什么 Hexo 固定 7.3.0**
NexT 8.20 只在 Hexo 7.x 上验证过，装 Hexo 8 可能出现渲染异常，所以 `package.json` 里锁在 `^7.3.0`。

**主题怎么升级**
```powershell
git -C themes/next fetch --depth=1 origin
# 或者重新克隆某个 tag 覆盖 themes/next
```
主题配置在根目录 `_config.next.yml`，不会被升级覆盖。
