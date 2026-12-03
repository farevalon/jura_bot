---
status: approved
---

# Developer setup

This guide takes you from a fresh machine to a passing `jura-bot doctor`. Choose your operating system once in any tab; every tab on the site follows that choice.

!!! warning "Synthetic data only"
    Never put real case files or real personal data into the repository, issues or test fixtures. Test data is generated with Faker.

## What you install

| Component | Why | Size |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Python 3.12, virtual environment, dependencies | small |
| [Ollama](https://ollama.com) | local LLM (`qwen3:8b`) and embeddings (`bge-m3`) | ~1 GB + 6.5 GB models |
| [Tesseract](https://github.com/tesseract-ocr/tesseract) with German and English | OCR for scanned PDFs (optional until you work on ingestion) | ~100 MB |
| spaCy `de_core_news_lg`, `en_core_web_lg` | name recognition for pseudonymization | ~1 GB |
| Git | version control, DCO sign-off | small |

Checklist:

- [ ] uv and Git installed
- [ ] Ollama installed and running
- [ ] Tesseract installed, with German (`deu`) and English (`eng`)
- [ ] Environment variables set (models and caches on the drive you want)
- [ ] Repository cloned, `uv sync --all-extras` done
- [ ] spaCy models installed, Ollama models pulled
- [ ] `uv run jura-bot doctor` shows only `[OK  ]`
- [ ] pre-commit hooks installed

## 1. Install the tools

=== "Windows"

    !!! tip "Keep large files off a full C: drive"
        Models and caches need about 10 GB. The steps below put the **programs** under `D:\Programs` and the **models and caches** in separate folders on D:. Keeping them apart means that uninstalling or upgrading a program never deletes downloaded models. Replace `D:` with any drive.

    **uv and Git**

    ```powershell
    winget install --id astral-sh.uv -e
    winget install --id Git.Git -e
    ```

    **Ollama on D:** the installer has no folder dialog; pass the folder on the command line. (1)
    { .annotate }

    1.  If an older Ollama is installed, uninstall it first (Settings → Apps → Ollama). Otherwise the installer reuses the old folder and ignores `/DIR`.

    ```powershell
    cd $env:USERPROFILE\Downloads          # where OllamaSetup.exe was saved
    .\OllamaSetup.exe /DIR="D:\Programs\Ollama"
    ```

    **Tesseract:** download the [UB-Mannheim installer](https://github.com/UB-Mannheim/tesseract/wiki), choose `D:\Programs\Tesseract-OCR`, and tick **German** under *Additional language data*.

    ??? question "Forgot to tick German?"
        Download the language file into the `tessdata` folder; no reinstall is needed:

        ```powershell
        Invoke-WebRequest https://github.com/tesseract-ocr/tessdata/raw/main/deu.traineddata `
          -OutFile D:\Programs\Tesseract-OCR\tessdata\deu.traineddata
        ```

=== "Linux"

    ```bash
    curl -LsSf https://astral.sh/uv/install.sh | sh
    curl -fsSL https://ollama.com/install.sh | sh
    sudo apt install git tesseract-ocr tesseract-ocr-deu tesseract-ocr-eng   # Debian/Ubuntu
    ```

    To store models elsewhere, set `OLLAMA_MODELS` for the Ollama service (`sudo systemctl edit ollama`, then add `Environment="OLLAMA_MODELS=/data/ollama"`).

=== "macOS"

    ```bash
    brew install uv git tesseract tesseract-lang
    brew install --cask ollama
    ```

!!! success "Check"
    In a **new** terminal: `uv --version`, `git --version`, `ollama --version` and `tesseract --list-langs` (must list `deu` and `eng`).

## 2. Environment variables

These variables decide where models, caches and jura_bot's own data are stored.

| Variable | Example (Windows) | What it moves |
|---|---|---|
| `OLLAMA_MODELS` | `D:\ollama\models` | Ollama models |
| `UV_CACHE_DIR` | `D:\.uv-cache` | uv download cache |
| `UV_PYTHON_INSTALL_DIR` | `D:\uv\python` | Python versions installed by uv |
| `HF_HOME` | `D:\hf-cache` | Hugging Face models (reranker) |
| `PRE_COMMIT_HOME` | `D:\pre-commit-cache` | pre-commit hook environments |
| `JURA_DATA_DIR` | `D:\jura_bot-data` | jura_bot data: vault, vector store, metadata |

=== "Windows"

    === "Setup script (recommended)"

        From the repository folder, in PowerShell, **without** administrator rights:

        ```powershell
        .\scripts\setup-dev-windows.ps1 -WhatIf   # (1)!
        .\scripts\setup-dev-windows.ps1           # (2)!
        ```

        1.  Dry run: shows what would change, changes nothing.
        2.  Creates the folders, sets the variables for your user, and adds Ollama and Tesseract to your user PATH if they are installed under `D:\Programs`. Use `-Root E:\` for another drive, `-ClaudeCode` to also move the Claude Code temporary folder, and `-Undo` to remove what it set.

        The script can run again safely: it never replaces PATH, only appends missing entries, and it keeps variables that already point elsewhere unless you pass `-Force`.

        ??? info "Script says “running scripts is disabled”?"
            Allow local scripts for your user once:

            ```powershell
            Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
            ```

    === "By hand"

        ```powershell
        setx OLLAMA_MODELS         "D:\ollama\models"
        setx UV_CACHE_DIR          "D:\.uv-cache"
        setx UV_PYTHON_INSTALL_DIR "D:\uv\python"
        setx HF_HOME               "D:\hf-cache"
        setx PRE_COMMIT_HOME       "D:\pre-commit-cache"
        setx JURA_DATA_DIR         "D:\jura_bot-data"
        ```

        !!! danger "Never use `setx` for PATH"
            `setx PATH ...` cuts the value at 1024 characters and copies the system PATH into your user PATH. Add entries without replacing the existing ones:

            ```powershell
            $p = [Environment]::GetEnvironmentVariable('Path','User')
            [Environment]::SetEnvironmentVariable('Path', "$p;D:\Programs\Tesseract-OCR", 'User')
            ```

            Or use the dialog: press ++win++, type *environment*, open **Edit environment variables for your account**, select **Path** → **Edit…** → **New**. Do not use **Edit text**, which replaces the whole value.

=== "Linux"

    Add to `~/.bashrc` (or `~/.zshrc`) only what you want to move, for example:

    ```bash
    export UV_CACHE_DIR=/data/uv-cache
    export HF_HOME=/data/hf-cache
    export JURA_DATA_DIR=/data/jura_bot
    ```

=== "macOS"

    Add to `~/.zshrc` only what you want to move, for example:

    ```bash
    export UV_CACHE_DIR=/Volumes/Data/uv-cache
    export JURA_DATA_DIR=/Volumes/Data/jura_bot
    ```

!!! important "Restart afterwards"
    New values only reach programs started **afterwards**. Quit Ollama (tray icon → *Quit*) and start it again, then close and reopen every terminal and your IDE.

## 3. Get the code and install

```sh
git clone https://github.com/farevalon/jura_bot.git
cd jura_bot
uv python install 3.12
uv sync --all-extras                        # (1)!
uv run jura-bot doctor --install-models     # (2)!
ollama pull qwen3:8b
ollama pull bge-m3
uv run pre-commit install --hook-type pre-commit --hook-type commit-msg
```

1.  Creates `.venv` with Python 3.12, every extra and the dev tools.
2.  Downloads the two spaCy models (about 1 GB) into `.venv`, then checks the whole environment.

!!! note "`uv sync` removes the spaCy models"
    The spaCy models are not in the lockfile, so a plain `uv sync` uninstalls them. Either run `uv run jura-bot doctor --install-models` again afterwards, or sync with `uv sync --all-extras --inexact`, which keeps packages that are not in the lockfile.

## 4. Check

```console
$ uv run jura-bot doctor
[OK  ] Python >= 3.12: 3.12.x
[OK  ] Ollama reachable: http://127.0.0.1:11434
[OK  ] Tesseract OCR installed: D:\Programs\Tesseract-OCR\tesseract.exe
[OK  ] spaCy model de_core_news_lg: installed
[OK  ] spaCy model en_core_web_lg: installed
```

Then run the tests and preview the documentation:

```sh
uv run pytest
uv run mkdocs serve --livereload     # developer docs at http://127.0.0.1:8000, reloads on save
uv run mkdocs serve -f mkdocs.public.yml   # public site (user guide, compliance)
```

## Troubleshooting

??? failure "`ollama` / `uv` / `tesseract` is not recognised"
    The folder is not on PATH, or the terminal was opened before PATH changed. Open a **new** terminal first. Then check your user PATH:

    ```powershell
    [Environment]::GetEnvironmentVariable('Path','User') -split ';'
    ```

    If it contains only one or two entries, it was overwritten (usually by `setx PATH` or *Edit text* in the dialog). Restore it from a terminal that was opened **before** the change, where `$env:Path` still holds the old list.

??? failure "Ollama installed to C: although I passed `/DIR`"
    An older installation was still registered. Uninstall Ollama, check that `%LOCALAPPDATA%\Programs\Ollama` is gone, and run the installer again with `/DIR`.

??? failure "`ollama list` is empty after a pull"
    A model is listed only after the download completes. If it never appears, Ollama was started before `OLLAMA_MODELS` was set: quit Ollama from the tray, start it again, and pull once more. Models already downloaded to `%USERPROFILE%\.ollama\models` can be moved instead of downloaded again:

    ```powershell
    robocopy "$env:USERPROFILE\.ollama\models" "D:\ollama\models" /E /MOVE
    ```

??? failure "`doctor` reports a missing spaCy model after `uv sync`"
    See the note in step 3: run `uv run jura-bot doctor --install-models`.

??? failure "`tesseract --list-langs` lacks `deu`"
    German was not selected during installation. See *Forgot to tick German?* in step 1.

## Undo

=== "Windows"

    ```powershell
    .\scripts\setup-dev-windows.ps1 -Undo
    ```

    This removes the variables and PATH entries the script set. Folders and downloaded models stay; delete them by hand if you no longer need them.

=== "Linux"

    Remove the `export` lines you added.

=== "macOS"

    Remove the `export` lines you added.
