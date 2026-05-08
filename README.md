# 🌱 Contribution Generator

> *Plant a forest in your contribution graph, one backdated commit at a time.*

A zero-dependency Python script that generates realistic, backdated git commits across any date range you choose. Built for filling out demo repositories, testing git tooling, learning how commit metadata works — and yes, for that other reason too.

---

## ✨ Features

- 🌿 **Backdated commits** across any date range, down to the second
- 🧠 **Smart distribution** — cluster commits onto active days instead of a suspiciously uniform sprinkle
- 💼 **Weekday-only mode** for that unbroken Mon–Fri streak
- 🕘 **Working hours mode** (09:00–18:00) so timestamps don't scream "bot"
- 🎲 **Reproducible runs** with `--seed`
- 🪄 **Dry-run preview** — see exactly what would happen before anything touches the repo
- 💻 **Interactive *and* CLI modes** — pick your poison
- 🛡️ **Pre-flight checks** — verifies git, repo, identity, and warns on dirty trees
- 🌐 **Cross-platform** — Windows (PowerShell / cmd), macOS, Linux
- 🎨 **Colorized output** that auto-disables when piping or when `NO_COLOR` is set
- 🪶 **Pure stdlib** — no `pip install` needed, ever

---

## 📑 Contents

1. [Quick Start](#-quick-start)
2. [How It Works](#-how-it-works)
3. [Usage](#-usage)
4. [Distribution Modes](#-distribution-modes)
5. [Requirements](#-requirements)
6. [Making Commits Actually Count on GitHub](#-making-commits-actually-count-on-github)
7. [Recipes](#-recipes)
8. [Troubleshooting](#-troubleshooting)
9. [Disclaimer](#-disclaimer)
10. [License](#-license)

---

## 🚀 Quick Start

```bash
# Drop main.py into the repo you want to populate
cd /path/to/your/repo

# Interactive mode — answers prompts step by step
python main.py

# Or hands-free: 50 commits over the last 90 days, weekdays only
python main.py --repo . --commits 50 --days 90 --skip-weekends --working-hours
```

That's it. No virtualenv, no requirements file, no setup.

---

## 🔧 How It Works

Each commit goes through three steps:

1. **Append** a timestamped line to a target file (default: `data.txt`)
2. **Stage** the change with `git add`
3. **Commit** with `GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE` set to a chosen past datetime

GitHub reads those date fields straight from commit metadata when drawing the contribution graph — so a commit *dated* `2024-03-17T14:32:11` lands in that day's square, even if you created it ten seconds ago.

Nothing about the commits is "fake" in a technical sense. They're real commits with real SHAs and real (back-set) timestamps. You can `git log` them, `git revert` them, push them anywhere.

---

## 📖 Usage

### Interactive mode

Run with no arguments and you'll be walked through:

- Repository path
- Number of commits
- File to modify
- Date range (30 / 90 / 365 day presets, or fully custom)
- Distribution flags (weekends, working hours, clustering)
- Dry run? yes/no

A preview of the first ten commits is printed before anything is written, and nothing happens without a final `y` confirmation.

### CLI mode

Pass `--repo`, `--commits`, and `--days` to bypass prompts entirely. Useful for scripting and for piping into your existing tooling.

| Flag | Purpose |
|---|---|
| `--repo PATH` | Repository to operate on |
| `--commits N` | Number of commits to generate |
| `--days N` | Spread across the last N days |
| `--filename NAME` | File to modify (default: `data.txt`) |
| `--skip-weekends` | Never commit on Sat/Sun |
| `--working-hours` | Restrict commit times to 09:00–18:00 |
| `--cluster` | Pile commits onto fewer "active" days |
| `--seed N` | Random seed — same input ⇒ same output |
| `--dry-run` | Preview only; don't actually commit |
| `--push` | Push to remote after success |
| `--yes` | Skip confirmation prompts (use with care) |

Run `python main.py --help` for the canonical version with defaults shown.

---

## 🎛️ Distribution Modes

The naive approach is to scatter N timestamps uniformly across the window. It works, but it looks like exactly what it is: a script. Real human commit patterns cluster — bursts of activity, quiet stretches, weekday-heavy, work-hour-heavy.

These three flags exist to fix that.

### `--skip-weekends`

Filters out Saturdays and Sundays. Self-explanatory.

### `--working-hours`

Caps timestamps to 09:00–18:00. Pair with `--skip-weekends` for a believable office cadence.

### `--cluster` *(the big one)*

Instead of spreading N commits across *every* day in the window, this picks roughly N/2 "active" days and stacks multiple commits on each, leaving the rest empty.

The result looks like an actual developer's history: bursts of work, quiet days, weekends off, the occasional crunch.

Stack all three for full effect:

```bash
python main.py --repo . --commits 80 --days 180 \
  --skip-weekends --working-hours --cluster
```

---

## 📋 Requirements

- **Python 3.10+** — the script uses modern type hint syntax (`X | None`, `list[...]`)
- **git** on your `PATH`
- A configured **git identity** — the script checks for `user.name` and `user.email` and bails with a helpful message if either is missing

No third-party packages. Standard library only.

---

## 🎯 Making Commits Actually Count on GitHub

This is the single biggest source of "I ran the script and nothing showed up" reports, so it gets its own section:

> **GitHub only counts a commit toward your contribution graph if the author email on that commit matches a verified email on your GitHub account.**

Before generating, run:

```bash
git config user.email "your-verified-email@example.com"
git config user.name  "Your Name"
```

Two more conditions:

- Commits must be on the repository's **default branch** (or `gh-pages`)
- For **private repositories**, enable *Include private contributions* in your GitHub profile settings

If your generated commits don't appear on the graph, it's almost always one of these three.

---

## 🧪 Recipes

**Fill out a year, weekdays only, modest pace**
```bash
python main.py --repo . --commits 200 --days 365 --skip-weekends --working-hours
```

**Realistic clustered history over six months**
```bash
python main.py --repo . --commits 120 --days 180 --skip-weekends --cluster
```

**Reproduce the exact same set of timestamps later**
```bash
python main.py --repo . --commits 50 --days 90 --seed 42
```

**Preview without writing anything**
```bash
python main.py --repo . --commits 50 --days 90 --dry-run
```

**Fully automated — no prompts, push when done**
```bash
python main.py --repo . --commits 50 --days 90 --yes --push
```

---

## 🐛 Troubleshooting

**`git config 'user.name' is not set`**
You haven't configured a git identity. See [Requirements](#-requirements).

**Commits succeed but don't show up on GitHub**
See [the GitHub section](#-making-commits-actually-count-on-github). 99% of the time it's the email match or the default branch.

**`Push failed`**
Usually means no remote is configured, the remote rejected non-fast-forward, or auth failed. The script doesn't try to be clever here — run `git push` manually and read the error.

**Working tree warning**
The script warns (but doesn't stop) if you have uncommitted changes. Those changes will get pulled into the first generated commit. Stash or commit them first if you want a clean run.

**Loops or weird counts with `--skip-weekends`**
If you ask for a window so narrow it has zero weekdays, the script gives up after a bounded number of attempts and reports a partial result rather than hanging.

---

## ⚠️ Disclaimer

This tool fakes nothing *technically* — every commit is real, with real metadata, valid in any git toolchain. But culturally, a public graph filled with `data.txt` appends doesn't fool anyone who clicks into a single repository. Recruiters who care about activity click through; the ones who don't, weren't going to be impressed by green squares anyway.

So: best used on **private repositories**, for git practice, for testing CI pipelines that depend on history shape, for populating demo repos, or for learning how `GIT_AUTHOR_DATE` actually works under the hood. If you do point it at a public repo, at least vary the file and message lists in the source — it's a five-minute edit and worth doing.

---

## 📜 License

MIT. Do whatever you want with it. Don't blame me.

---

<sub>🌱 Built with caffeine, `subprocess`, and zero remorse.</sub>
