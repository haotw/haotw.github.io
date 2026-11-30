#!/usr/bin/env python3
"""一键发布 Hexo 博客：清理 → 构建 → 备份源码 → 部署到 GitHub Pages。

用法：
    python tools/publish.py                       # 提交信息自动生成
    python tools/publish.py -m "post: 新文章"      # 自定义提交信息
    python tools/publish.py --dry-run             # 只构建，不提交不部署

说明：
    - 部署用 hexo deploy（推 public/ 到 main 分支）
    - 备份源码用 git push（推 source 分支）
    - 会自动处理 GitHub 连通性：代理端口没开就切直连，直连失败且有代理就切代理
"""

from __future__ import annotations

import argparse
import datetime
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GITHUB_REMOTE = "https://github.com/haotw/haotw.github.io.git"
PROXY_CONFIG_KEY = "http.https://github.com.proxy"
PROXY_CANDIDATES = ["http://127.0.0.1:12450", "http://127.0.0.1:7890", "http://127.0.0.1:7897"]

CONNECTION_ERRORS = (
    "Connection was reset",
    "Failed to connect",
    "Recv failure",
    "Could not resolve host",
    "Connection timed out",
    "SSL_ERROR_SYSCALL",
    "SSL_read",
    "OpenSSL",
    "RPC failed",
    "early EOF",
    "remote end hung up",
    "unexpected eof",
)


# ─────────────────────────── 基础工具 ───────────────────────────

def run(cmd: str, *, check: bool = False) -> subprocess.CompletedProcess:
    """执行命令，返回结果（不实时刷屏，避免输出太乱）。"""
    result = subprocess.run(
        cmd,
        cwd=ROOT,
        shell=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        die(f"命令失败：{cmd}", output(result))
    return result


def output(result: subprocess.CompletedProcess) -> str:
    return (result.stdout or "") + (result.stderr or "")


def die(message: str, detail: str = "") -> None:
    print(f"\n❌ {message}")
    if detail.strip():
        tail = detail.strip().splitlines()[-12:]
        print("   " + "\n   ".join(tail))
    sys.exit(1)


def step(title: str) -> None:
    print(f"\n▶ {title}")


def port_open(url: str) -> bool:
    match = re.match(r"https?://([\d.]+):(\d+)", url)
    if not match:
        return False
    host, port = match.group(1), int(match.group(2))
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1.0)
        return sock.connect_ex((host, port)) == 0


# ─────────────────────── GitHub 连通性处理 ───────────────────────

def configured_proxy() -> str:
    result = run(f"git config --global --get {PROXY_CONFIG_KEY}")
    return (result.stdout or "").strip()


def set_proxy(url: str) -> None:
    run(f"git config --global {PROXY_CONFIG_KEY} {url}")
    print(f"   已设置 git 代理：{url}")


def clear_proxy() -> None:
    run(f"git config --global --unset {PROXY_CONFIG_KEY}")


def prepare_network() -> None:
    """部署前整理代理配置：配置了但端口没开，就撤掉；都没开就直连试试。"""
    current = configured_proxy()
    if current:
        if port_open(current):
            print(f"   代理可用：{current}")
            return
        print(f"   代理 {current} 端口未监听，已切回直连")
        clear_proxy()

    for candidate in PROXY_CANDIDATES:
        if port_open(candidate):
            set_proxy(candidate)
            return

    print("   未检测到可用代理，使用直连")


def retry_with_proxy_on_connection_error(result: subprocess.CompletedProcess) -> bool:
    """连接类错误时尝试切到可用代理并返回 True（调用方负责重试）。"""
    detail = output(result)
    if not any(key in detail for key in CONNECTION_ERRORS):
        return False
    for candidate in PROXY_CANDIDATES:
        if port_open(candidate):
            print(f"\n   连接失败，检测到可用代理，切换后重试：{candidate}")
            set_proxy(candidate)
            return True
    print("\n   连接 GitHub 失败，且本机没有可用代理。")
    print("   如果你有代理软件，打开它再重试；或者手动设置：")
    print("   git config --global http.https://github.com.proxy http://127.0.0.1:端口")
    return False


def run_with_retries(cmd: str, attempts: int = 3) -> subprocess.CompletedProcess:
    """网络命令重试：先试直连，失败后换代理或等几秒再试。"""
    result = run(cmd)
    for attempt in range(2, attempts + 1):
        if result.returncode == 0:
            return result
        if retry_with_proxy_on_connection_error(result):
            pass  # 已切换到代理
        else:
            print(f"   网络不稳定，3 秒后重试（第 {attempt}/{attempts} 次）")
            time.sleep(3)
        result = run(cmd)
    return result


# ─────────────────────────── 各步骤 ───────────────────────────

def build() -> None:
    step("清理旧产物")
    run("npx hexo clean", check=True)

    step("构建站点")
    result = run("npx hexo generate", check=True)
    match = re.search(r"(\d+) files generated", output(result))
    count = match.group(1) if match else "?"
    print(f"   生成 {count} 个文件")

    if not (ROOT / "public" / "index.html").is_file():
        die("public/index.html 不存在，构建可能失败")


def commit_and_push(message: str) -> None:
    step("备份源码到 source 分支")

    run("git add -A", check=True)
    staged = run("git diff --cached --name-only").stdout.strip()

    if not staged:
        print("   源码没有变化，不需要提交")
    else:
        files = len(staged.splitlines())
        quoted = message.replace('"', '\\"')
        result = run(f'git commit -m "{quoted}"')
        if result.returncode != 0:
            die("提交失败", output(result))
        print(f"   已提交 {files} 个文件：{message}")

    # 上一次可能提交成功但推送失败，所以这里按「本地领先远端多少」决定是否推送
    run("git fetch origin source --quiet")
    ahead = run("git rev-list --count origin/source..source").stdout.strip()
    if ahead in ("", "0"):
        print("   远端已是最新，无需推送")
        return

    print(f"   有 {ahead} 个提交待推送")
    push = run_with_retries("git push origin source")
    if push.returncode != 0:
        die("推送源码失败", output(push))
    print("   源码已推送")


def deploy() -> None:
    step("部署到 GitHub Pages")
    result = run_with_retries("npx hexo deploy")

    detail = output(result)
    if result.returncode != 0 or "Deploy done" not in detail:
        die("部署失败", detail)

    pushed = re.search(r"([0-9a-f]{7,})\.\.([0-9a-f]{7,})\s+HEAD -> main", detail)
    if pushed:
        print(f"   main 分支已更新：{pushed.group(1)} → {pushed.group(2)}")
    else:
        print("   部署完成（本次无变更或已是最新）")


# ─────────────────────────── 入口 ───────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="一键发布 Hexo 博客")
    parser.add_argument("-m", "--message", default="", help="git 提交信息")
    parser.add_argument("--dry-run", action="store_true", help="只构建，不提交也不部署")
    parser.add_argument("--skip-deploy", action="store_true", help="提交源码但不部署")
    args = parser.parse_args(argv)

    if not (ROOT / "package.json").is_file():
        die(f"看起来这里不是博客根目录：{ROOT}")

    message = args.message or f"post: 更新站点 {datetime.datetime.now():%Y-%m-%d %H:%M}"

    print(f"博客目录：{ROOT}")
    prepare_network()

    build()

    if args.dry_run:
        print("\n✅ 构建完成（dry-run，未提交也未部署）")
        return 0

    commit_and_push(message)

    if args.skip_deploy:
        print("\n✅ 源码已备份（--skip-deploy，未部署）")
        return 0

    deploy()
    print("\n✅ 发布完成：https://haotw.github.io")
    print("   GitHub Pages 约需 30~60 秒完成更新")
    return 0


if __name__ == "__main__":
    sys.exit(main())
