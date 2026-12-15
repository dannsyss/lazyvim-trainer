#!/usr/bin/env python3
"""LazyVim Trainer — тренажёр клавиш LazyVim в терминале.

Запуск:
    python3 trainer.py            # все темы по кругу
    python3 trainer.py --topic 03 # только одна тема (файл questions/03-*.json)
    python3 trainer.py --shuffle  # вопросы в случайном порядке
    python3 trainer.py --list     # показать темы

Отвечать нужно комбинацией клавиш, например: <leader>ff  или  gd  или  :wq
Пробел в ответе можно писать как <Space>; <leader> = Space.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

QUESTIONS_DIR = Path(__file__).parent / "questions"

# --- цвета (отключаются, если не терминал) ----------------------------------
USE_COLOR = sys.stdout.isatty()


def c(code: str, text: str) -> str:
    if not USE_COLOR:
        return text
    return f"\033[{code}m{text}\033[0m"


def green(t: str) -> str:
    return c("32", t)


def red(t: str) -> str:
    return c("31", t)


def yellow(t: str) -> str:
    return c("33", t)


def dim(t: str) -> str:
    return c("2", t)


def bold(t: str) -> str:
    return c("1", t)


def cyan(t: str) -> str:
    return c("36", t)


# --- нормализация ответа ----------------------------------------------------
def normalize(answer: str) -> str:
    """Привести ответ к сравнимому виду.

    Терпим к разным способам записи одной и той же комбинации:
    "<Space>ff", " ff", "<leader>ff", "SPACE ff", "<spc>ff" -> "<leader>ff"
    "<C-w>v", "Ctrl+w v", "C-w v" -> "<c-w>v"
    """
    s = answer.strip().lower()
    if not s:
        return ""

    # просто ведущий пробел = leader (проверяем до замены префиксов)
    if s.startswith(" "):
        s = "<leader>" + s[1:]
    # варианты записи <leader>
    for token in ("<leader>", "<space>", "<spc>", "space ", "leader "):
        if s.startswith(token):
            s = "<leader>" + s[len(token):]
            break
    s = s.replace("<leader> ", "<leader>")

    # Ctrl-нотация: "Ctrl+w v", "C-w v", "<c-w>v" -> "<c-w>v"
    s = s.replace("ctrl+", "<c-").replace("ctrl-", "<c-")
    s = s.replace("<c-", "\x00")  # временный маркер, чтобы не путать с "c-"
    s = s.replace("c-", "")  # "C-w v" -> "w v"
    s = s.replace("\x00", "<c-")

    # "Shift+k" -> "k"
    s = s.replace("shift+", "").replace("shift ", "")

    # убрать все пробелы: "<c-w> v" -> "<c-w>v"
    s = s.replace(" ", "")
    return s


def is_correct(given: str, question: dict) -> bool:
    variants = {normalize(question["keys"])}
    for alias in question.get("aliases", []):
        variants.add(normalize(alias))
    got = normalize(given)
    return got in variants


# --- загрузка вопросов ------------------------------------------------------
def load_themes() -> list[tuple[str, dict]]:
    themes = []
    for path in sorted(QUESTIONS_DIR.glob("*.json")):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        themes.append((path.stem, data))
    return themes


def ask(prompt: str) -> str:
    try:
        return input(prompt)
    except EOFError:
        print()
        sys.exit(0)
    except KeyboardInterrupt:
        print("\n" + dim("Прервано."))
        sys.exit(0)


# --- основная логика --------------------------------------------------------
def run_theme(theme_id: str, theme: dict, args) -> tuple[int, int]:
    meta = theme["meta"]
    questions = list(theme["questions"])
    if args.shuffle:
        random.shuffle(questions)

    print()
    print(bold(cyan(f"══ {meta['title']} ══")))
    print(dim(meta["description"]))
    print(dim(f"Вопросов: {len(questions)}   Подсказка: h   Выход: q"))
    print()

    correct = 0
    wrong: list[dict] = []

    for i, q in enumerate(questions, 1):
        print(dim(f"[{i}/{len(questions)}]"), bold(q["prompt"]))

        attempts = 0
        while True:
            answer = ask("  → ").strip()
            if answer.lower() in {"q", "quit", "exit"}:
                _summary(correct, len(questions), wrong)
                return correct, len(questions)
            if answer.lower() in {"h", "?", "help"}:
                print(dim(f"  подсказка: {q['hint']}"))
                continue
            if answer.lower() in {"s", "skip"}:
                print(yellow(f"  пропущено. Правильно: {q['keys']}"))
                wrong.append(q)
                break
            if not answer:
                continue

            if is_correct(answer, q):
                correct += 1
                print(green("  ✓ верно"))
                if attempts == 0:
                    print(dim(f"    {q['hint']}"))
                break

            attempts += 1
            if attempts == 1:
                print(red("  ✗ не то."), dim(f"подсказка: {q['hint']}"))
                print(dim("    ещё попытка, либо s — показать ответ"))
            else:
                print(red(f"  ✗ правильно: {q['keys']}"))
                wrong.append(q)
                break
        print()

    _summary(correct, len(questions), wrong)
    return correct, len(questions)


def _summary(correct: int, total: int, wrong: list[dict]) -> None:
    print(bold("─" * 50))
    pct = round(100 * correct / total) if total else 0
    color = green if pct >= 80 else (yellow if pct >= 50 else red)
    print(f"Результат: {color(f'{correct}/{total}')}  ({pct}%)")

    if wrong:
        print()
        print(bold("Стоит повторить:"))
        for q in wrong:
            print(f"  {yellow(q['keys']):<16} {q['prompt']}")
    else:
        print(green("Всё верно. Отлично!"))
    print(bold("─" * 50))


def list_themes(themes: list[tuple[str, dict]]) -> None:
    print(bold("\nДоступные темы:\n"))
    for theme_id, theme in themes:
        meta = theme["meta"]
        print(f"  {cyan(theme_id):<6} {meta['title']}")
        print(dim(f"         {meta['description']}"))
        print(dim(f"         вопросов: {len(theme['questions'])}"))
    print()
    print(dim("Запуск одной темы:  python3 trainer.py --topic " + themes[0][0]))
    print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Тренажёр клавиш LazyVim",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--topic", "-t", help="только одна тема, например 01 или 03")
    parser.add_argument(
        "--shuffle", "-s", action="store_true", help="перемешать вопросы"
    )
    parser.add_argument("--list", "-l", action="store_true", help="показать темы")
    args = parser.parse_args()

    themes = load_themes()
    if not themes:
        print(red(f"Не найдено файлов вопросов в {QUESTIONS_DIR}"), file=sys.stderr)
        sys.exit(1)

    if args.list:
        list_themes(themes)
        return

    if args.topic:
        chosen = [(tid, t) for tid, t in themes if tid.startswith(args.topic)]
        if not chosen:
            print(
                red(
                    f"Тема '{args.topic}' не найдена. Есть: "
                    + ", ".join(tid for tid, _ in themes)
                ),
                file=sys.stderr,
            )
            sys.exit(1)
        themes = chosen

    total_correct = total_questions = 0
    for theme_id, theme in themes:
        good, tot = run_theme(theme_id, theme, args)
        total_correct += good
        total_questions += tot
        if len(themes) > 1:
            ans = (
                ask(bold("Дальше? [Enter] — следующая тема, q — выход: "))
                .strip()
                .lower()
            )
            if ans == "q":
                break

    if len(themes) > 1 and total_questions:
        print()
        pct = round(100 * total_correct / total_questions)
        print(bold(f"ИТОГО: {total_correct}/{total_questions} ({pct}%)"))
        print()


if __name__ == "__main__":
    main()
