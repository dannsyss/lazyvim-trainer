#!/usr/bin/env python3
"""LazyVim Trainer — практические задания.

Создаёт песочницу с настоящим git-репозиторием и локальным «origin»
(пустой bare-репозиторий, чтобы push работал без интернета).
Дальше вы выполняете задачу — руками, в Neovim — а тренажёр проверяет
итоговое состояние файлов и git.

Запуск:
    python3 tasks.py                 # все задания по порядку
    python3 tasks.py --list          # список тем
    python3 tasks.py --topic 01      # одна тема
    python3 tasks.py --watch         # ждать выполнения (не надо жать Enter)
    python3 tasks.py --reset         # сбросить песочницу к началу
    python3 tasks.py --hint          # показывать подсказку сразу

Песочница: ./sandbox/repo  (открывать в Neovim: cd sandbox/repo && nvim)
Удалённый репозиторий: ./sandbox/remote.git
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent
TASKS_DIR = ROOT / "tasks"
SANDBOX = ROOT / "sandbox"
REPO = SANDBOX / "repo"
REMOTE = SANDBOX / "remote.git"

USE_COLOR = sys.stdout.isatty()


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def green(t: str) -> str:
    return _c("32", t)


def red(t: str) -> str:
    return _c("31", t)


def yellow(t: str) -> str:
    return _c("33", t)


def cyan(t: str) -> str:
    return _c("36", t)


def bold(t: str) -> str:
    return _c("1", t)


def dim(t: str) -> str:
    return _c("2", t)


# --- запуск команд ----------------------------------------------------------
def sh(cmd: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Выполнить shell-команду и вернуть результат.

    Если cwd (песочница) ещё не создан, работаем в корне проекта — иначе
    subprocess падает с FileNotFoundError на несуществующем каталоге.
    """
    workdir = cwd or REPO
    if not Path(workdir).is_dir():
        workdir = Path(__file__).parent
    return subprocess.run(
        cmd,
        shell=True,
        cwd=str(workdir),
        capture_output=True,
        text=True,
        executable="/bin/bash",
    )


def check(cmd: str) -> bool:
    """Команда-проверка: успех = код 0."""
    return sh(cmd).returncode == 0


# --- песочница --------------------------------------------------------------
def sandbox_ready() -> bool:
    return (REPO / ".git").is_dir()


def init_sandbox() -> None:
    """Создать песочницу с нуля: bare-remote + рабочий репозиторий."""
    if SANDBOX.exists():
        shutil.rmtree(SANDBOX)
    REPO.mkdir(parents=True)

    # «Удалённый» репозиторий — обычный bare на диске
    SANDBOX.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "--bare", "-q", str(REMOTE)], check=True)

    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=str(REPO), check=True)
    # иначе коммит упадёт на чистой машине
    subprocess.run(
        ["git", "config", "user.name", "LazyVim Trainer"], cwd=str(REPO), check=True
    )
    subprocess.run(
        ["git", "config", "user.email", "trainer@example.com"],
        cwd=str(REPO),
        check=True,
    )
    subprocess.run(
        ["git", "remote", "add", "origin", str(REMOTE)], cwd=str(REPO), check=True
    )

    (REPO / "README.md").write_text(
        "# Песочница LazyVim Trainer\n\nЭтот репозиторий создан для тренировки.\n",
        encoding="utf-8",
    )
    sh("git add README.md && git commit -q -m 'chore: initial commit'")
    sh("git push -q -u origin main")

    # запомнить исходный коммит: к нему откатываемся перед каждым заданием
    base = sh("git rev-parse HEAD").stdout.strip()
    (SANDBOX / "base_commit").write_text(base + "\n")


def ensure_sandbox(reset: bool) -> None:
    if reset or not sandbox_ready():
        print(dim("Создаю песочницу…"))
        init_sandbox()
        print(dim(f"  рабочая копия: {REPO}"))
        print(dim(f"  «origin»:      {REMOTE}"))


# --- задания ----------------------------------------------------------------
def load_topics() -> list[tuple[str, dict]]:
    topics = []
    for path in sorted(TASKS_DIR.glob("*.json")):
        with open(path, encoding="utf-8") as f:
            topics.append((path.stem, json.load(f)))
    return topics


def run_setup(commands: list[str] | None) -> None:
    for cmd in commands or []:
        sh(cmd)


def reset_to_clean() -> None:
    """Вернуть репозиторий и «origin» к исходному состоянию перед заданием.

    Важно: если делать просто reset --hard origin/main, коммит, отправленный
    push-заданием, останется в origin и «протечёт» в следующие задания.
    Поэтому запоминаем SHA исходного коммита (sandbox/base_commit) и
    откатываем к нему и локальную ветку, и remote.
    """
    base_file = SANDBOX / "base_commit"
    base = base_file.read_text().strip() if base_file.exists() else None

    sh("git checkout -q main 2>/dev/null || true")
    sh("git reset -q --hard 2>/dev/null || true")
    sh("git clean -qfdx 2>/dev/null || true")
    # удалить локальные ветки, оставшиеся от предыдущих заданий
    for branch in sh(
        "git for-each-ref --format=%(refname:short) refs/heads/"
    ).stdout.split():
        branch = branch.strip()
        if branch and branch != "main":
            sh(f"git branch -q -D {branch} 2>/dev/null || true")

    if base:
        sh(f"git reset -q --hard {base}")
        sh("git push -q -f origin main")


def show_task(task: dict, index: int, total: int, show_hint: bool) -> None:
    print()
    print(bold(cyan(f"[{index}/{total}] {task['title']}")))
    print()
    for line in task["goal"].strip().splitlines():
        print(f"  {line}")
    print()
    if task.get("in_editor"):
        print(dim("  Делать в Neovim:  cd sandbox/repo && nvim"))
    if show_hint and task.get("hint"):
        print(yellow("  Подсказка: ") + task["hint"])
    else:
        print(dim("  h — подсказка, s — показать решение, q — выход"))


def wait_for_user(task: dict, watch: bool) -> str:
    """Дождаться выполнения. Возвращает 'done' | 'skip' | 'quit'."""
    if watch:
        print(dim("  Жду выполнения… (Ctrl+C — выйти)"))
        try:
            while True:
                if check(task["check"]):
                    return "done"
                time.sleep(2)
                print(dim("."), end="", flush=True)
        except KeyboardInterrupt:
            print()
            return "skip"

    while True:
        try:
            answer = input(
                bold("  Enter — проверить, h — подсказка, s — решение, q — выход: ")
            )
        except (EOFError, KeyboardInterrupt):
            print()
            return "quit"

        answer = answer.strip().lower()
        if answer == "q":
            return "quit"
        if answer in {"h", "?"}:
            print(yellow("  Подсказка: ") + task.get("hint", "—"))
            continue
        if answer == "s":
            print(yellow("  Решение: ") + task.get("solution", "—"))
            if input(dim("  Считать пропущенным? [y/N]: ")).strip().lower() == "y":
                return "skip"
            continue
        if answer in {"skip", "n"}:
            return "skip"
        return "done"


def explain_failure(task: dict) -> None:
    """Показать текущее состояние, чтобы было видно, чего не хватает."""
    print(red("  ✗ пока не выполнено"))
    state = sh("git status --short --branch").stdout.strip()
    if state:
        print(dim("    git status:"))
        for line in state.splitlines():
            print(dim("      " + line))
    log = sh("git log --oneline -5").stdout.strip()
    if log:
        print(dim("    последние коммиты:"))
        for line in log.splitlines():
            print(dim("      " + line))


def run_topic(topic_id: str, topic: dict, args) -> tuple[int, int]:
    tasks = topic["tasks"]
    print()
    print(bold(cyan(f"══ {topic['meta']['title']} ══")))
    print(dim(topic["meta"]["description"]))
    print(dim(f"Заданий: {len(tasks)}"))

    done = skipped = 0
    judged = 0
    skipped_list: list[dict] = []

    for i, task in enumerate(tasks, 1):
        reset_to_clean()
        run_setup(task.get("setup"))
        show_task(task, i, len(tasks), args.hint)

        while True:
            action = wait_for_user(task, args.watch)
            if action == "quit":
                _summary(done, len(tasks), skipped_list, judged)
                return done, len(tasks)
            if action == "skip":
                print(yellow(f"  пропущено. Решение: {task.get('solution', '—')}"))
                skipped += 1
                judged += 1
                skipped_list.append(task)
                break
            if check(task["check"]):
                print(green("  ✓ готово"))
                done += 1
                judged += 1
                break
            explain_failure(task)

    _summary(done, len(tasks), skipped_list, judged)
    return done, len(tasks)


def _summary(done: int, total: int, skipped: list[dict], attempted: int = 0) -> None:
    print()
    print(bold("─" * 60))
    judged = max(attempted, done)
    pct = round(100 * done / judged) if judged else 0
    color = green if pct == 100 and judged else (yellow if pct >= 50 else red)
    print(f"Выполнено: {color(f'{done}/{judged}')}  ({pct}%)")
    if skipped:
        print()
        print(bold("Не сделано:"))
        for t in skipped:
            print(f"  {yellow(t['title'])}")
            print(dim(f"    {t.get('solution', '')}"))
    print(bold("─" * 60))
    print(dim("Песочница сохранилась. Сбросить: python3 tasks.py --reset"))


def list_topics(topics: list[tuple[str, dict]]) -> None:
    print(bold("\nТемы практических заданий:\n"))
    for topic_id, topic in topics:
        print(f"  {cyan(topic_id):<32} {topic['meta']['title']}")
        print(dim(f"  {'':<32} {topic['meta']['description']}"))
        print(dim(f"  {'':<32} заданий: {len(topic['tasks'])}"))
    print()
    print(dim("Запуск: python3 tasks.py --topic " + topics[0][0]))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Практические задания: git и редактирование в Neovim",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--topic", "-t", help="одна тема, например 01")
    parser.add_argument(
        "--watch", "-w", action="store_true", help="ждать выполнения автоматически"
    )
    parser.add_argument(
        "--reset", "-r", action="store_true", help="пересоздать песочницу"
    )
    parser.add_argument(
        "--hint", action="store_true", help="показывать подсказки сразу"
    )
    parser.add_argument("--list", "-l", action="store_true", help="список тем")
    args = parser.parse_args()

    if sh("git --version").returncode != 0:
        print(red("Нужен git в PATH"), file=sys.stderr)
        sys.exit(1)

    topics = load_topics()
    if not topics:
        print(red(f"Нет файлов заданий в {TASKS_DIR}"), file=sys.stderr)
        sys.exit(1)

    if args.list:
        list_topics(topics)
        return

    ensure_sandbox(args.reset)

    if args.topic:
        chosen = [(tid, t) for tid, t in topics if tid.startswith(args.topic)]
        if not chosen:
            print(red(f"Тема '{args.topic}' не найдена"), file=sys.stderr)
            print(dim("Есть: " + ", ".join(tid for tid, _ in topics)), file=sys.stderr)
            sys.exit(1)
        topics = chosen

    done = total = 0
    for topic_id, topic in topics:
        d, t = run_topic(topic_id, topic, args)
        done += d
        total += t
        if len(topics) > 1 and (topic_id, topic) != topics[-1]:
            try:
                if (
                    input(bold("Дальше? [Enter] — следующая тема, q — выход: "))
                    .strip()
                    .lower()
                    == "q"
                ):
                    break
            except (EOFError, KeyboardInterrupt):
                print()
                break

    if len(topics) > 1 and total:
        print()
        print(bold(f"ИТОГО: {done}/{total} ({round(100 * done / total)}%)"))


if __name__ == "__main__":
    main()
