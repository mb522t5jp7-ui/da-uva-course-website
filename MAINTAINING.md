# Maintaining the course website

Built with [Quarto](https://quarto.org) and published on GitHub Pages.

## Working on the site

```bash
quarto preview      # live preview at http://localhost:4200
quarto render       # build into _site/
```

## Adding content

- **New notebook in an existing folder:** just add it and push. It appears in the sidebar, the week's table and student sync automatically.
- **New week/folder:** copy an existing `N_DAN/index.qmd`, then add the folder to the `navbar` menu and `sidebar` in `_quarto.yml`.
  Every top-level folder that doesn't start with `_` or `.` is synced to students by `course.py`.
- Notebooks are shown **with their saved outputs**, so run them before you commit.
- Page titles come from the first `# Heading` in each notebook. Give every notebook one.

## Runnable cells in the browser

Notebooks listed under `course: live-notebooks:` in `_quarto.yml` get a
**Run Code** button on every code cell (Python runs in the student's browser
via quarto-live/Pyodide; the filter is `_filters/notebook-live.lua`). Their
saved outputs are hidden, so students see their own results.

The filter also:
- installs seaborn, scikit-learn, statsmodels or scipy when the notebook
  imports them (pandas, numpy and matplotlib load by themselves);
- copies data files named in the code (e.g. `pd.read_csv('websites.csv')`)
  into the browser, if they sit next to the notebook and are under 5 MB.
  Also add such files under `resources:` in `_quarto.yml`, or the site
  won't publish them;
- removes Jupyter-only lines such as `%matplotlib inline` and `!pip ...`;
- shows a note above cells that use a package the browser lacks
  (pandas_profiling, shap, lime, ollama, nltk).

Charts appear automatically at the end of a cell, as in Jupyter. This needs
a small patch in `_extensions/r-wasm/live/resources/live-runtime.js` (marked
`[course site patch]`, inside a base64-encoded block). If you update
quarto-live (`quarto update`), charts will only appear with `plt.show()`
until the patch is re-applied.

Do not list notebooks that use shap, lime, ollama, nltk or pandas_profiling,
large data files, or files that are not in the repository. `input()` does
not work in the browser (the page shows a note above such cells). All other
notebooks stay read-only, with Download and Open in Colab buttons.

## Solutions

Any notebook with **"solved" or "solution"** in its name (any capitalisation) is **kept out of git, the website and student sync**
(`.gitignore`, `_quarto.yml`, `course.py`). Keep them on your own computer. To release one, rename it, for example to `..._answers.ipynb`.

## First-time GitHub setup

1. Replace `mb522t5jp7-ui/da-course` in `_quarto.yml`, `course.py` and `setup.qmd`.
2. Push to GitHub, then go to **Settings → Pages → Source: GitHub Actions**.
3. Every push to `main` now rebuilds the site (`.github/workflows/publish.yml`).

## Student sync (`course.py`)

Students run `uv run https://<user>.github.io/<repo>/course.py`. It downloads the repo ZIP from GitHub (no Git needed),
copies the week folders into `~/DA-course`, never overwrites files the student edited, and opens JupyterLab.
