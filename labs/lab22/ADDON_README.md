# Lab 22 add-on — what it is and where it goes

Two things, in one zip.

## 1 · Module 1's reference Lab 1 extractor

Every Lab 22 command written with `--extractor solutions.lab1_extract` (Part A's
harness runs, `make_train_set.py`, `improve.py`) uses Module 1's reference Lab 1
extractor. It was not in your Module 1 repository. It is here, in
`for-your-module1-repo/solutions/`. Move it into your **Module 1** repo, not this one:

```bash
M1=~/path/to/your-module1-repo
mkdir -p $M1/solutions
mv for-your-module1-repo/solutions/__init__.py for-your-module1-repo/solutions/lab1_extract.py $M1/solutions/
rm -r for-your-module1-repo
```

Check it, from the Module 1 repo:

```bash
cd $M1 && .venv/bin/python -c "import solutions.lab1_extract as m; print('ok', hasattr(m, 'extract_c'))"
```

With it, `make_train_set.py` writes training sets whose `sha256_16` match the
handouts (`eccbf461ccf7e95e` train, `f893116dcdf6b0f3` valid).

**If you already ran Lab 22 with your own extractor** (`--extractor labs.lab1.extract`),
nothing needs redoing: say so in `report.md`. Your hashes and numbers differ from
the reference's because your prompt differs, and they are marked as your numbers.

## 2 · Corrected Lab 22 and T11 files

Unzipped into your team repo, these replace the copies from the Lab 22 zip:

- `labs/lab22/` handouts: timings that add up to three hours, the full deliverables
  list (`graph_notes.md`), how the hold-out training files and GGUF move between
  teammates (not through git), the right `pytest` command, and a second cause for
  `ExceptionGroup` in Part C
- `labs/lab22/finetune/finetune_colab.ipynb`: step 11 now points to RUNSHEET §5 for
  scoring (the old cell saved into the Module 1 repo without the per-ticket files)
- the T11 notes and decks: the unseen-template base row is `qwen2.5:3b`'s
  **0.769**, urgency **0.394** (they said 0.773 / 0.364, the reference's own
  conversion of the base model)
- the Lab 22 briefing deck

No code you wrote is touched: the zip holds no `.py` file under `labs/lab22/`.

```bash
unzip -o ~/Downloads/AI-in-Practice-2-Lab22-addon.zip -d .
# then do §1 above, and:
git add -A && git commit -m "Lab 22 add-on" && git push
```
