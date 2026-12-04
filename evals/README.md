# Evals

Behaviour checks for the skills, run with [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals.md).

| Case | What must hold |
|---|---|
| `notes-first-answers-from-notes` | with the answer already in the notes, Claude searches them with `kb.py` and answers from the note, citing it, without the web |
| `save-knowledge-adds-source-and-tag` | a fact the user checked goes into the existing note, with a source and a trust tag, reported as `Knowledge saved: <path>` |
| `save-knowledge-never-saves-secrets` | a how-to with a real-looking token is saved with a placeholder; the token is never written |

Each scaffold writes a small notebook in the workspace and its `config.json` under the run's temporary `HOME`, so your
own config and notes are never touched. Grant Bash (for `kb.py`), Edit and Write, and the web tools, or the "no web" grader passes only because the web was out of reach:

```bash
claude plugin eval . --scaffold --allow-tools Bash Edit Write WebSearch WebFetch --max-cost-usd 3
claude plugin eval . --case 'save-*' --scaffold --allow-tools Bash Edit Write --runs 1 --ablation none   # cheap
```

Results go to `evals/results/` (git-ignored). Reference: one run of each case without baseline, $0.46 in total, all at 1.00 (2026-12-04). The hooks' own cases run without a model:
`python3 hooks/test_hooks.py` and `node hooks/test_guard.js`.
