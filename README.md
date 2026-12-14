# Digital Analytics with Python: course website

Built with [Quarto](https://quarto.org) and published on GitHub Pages.

## Working on the site

```bash
quarto preview      # live preview at http://localhost:4200
quarto render       # build into _site/
```

## Adding content

- Put a week's notebooks in a folder named like `2_DA2/` (the `<number>_` prefix is what `course.py` syncs).
- Add a `2_DA2/index.qmd` overview page, then add the week to `navbar`, `sidebar` and `render` in `_quarto.yml`.
- Notebooks are shown **with their saved outputs**, so run them before you commit.

## Solutions

Files named `*_SOLVED.ipynb` / `*_Solved.ipynb` are **left out of the website and out of student sync**.
To release one, remove the matching `!` exclusion line(s) in `_quarto.yml`.
⚠️ If this repository is **public**, solutions are still visible on GitHub. Keep them in a separate private repo if that matters.

## First-time GitHub setup

1. Replace `mb522t5jp7-ui/da-course` in `_quarto.yml`, `course.py` and `setup.qmd`.
2. Push to GitHub, then go to **Settings → Pages → Source: GitHub Actions**.
3. Every push to `main` now rebuilds the site (`.github/workflows/publish.yml`).

## Student sync (`course.py`)

Students run `uv run https://<user>.github.io/<repo>/course.py`. It downloads the repo ZIP from GitHub (no Git needed),
copies the week folders into `~/DA-course`, never overwrites files the student edited, and opens JupyterLab.
