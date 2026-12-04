# Meme Tournament

A single-elimination tournament bracket for end-of-semester meme competitions. Students submit memes, the instructor runs the bracket on a projector, and the class votes by calling out their pick.

---

## Setup

Dependencies are managed with [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

---

## Configuration

The easiest way to pick a semester is to name folders `<course>_<semester>_images/` and pass the prefix:

```bash
uv run tournament.py 1050_s27   # uses 1050_s27_images/ (or 1050_s27_imgs/) and 1050_s27_winners/
```

Without an argument, the folders come from `settings.py`:

```python
images_dir = "images"   # folder containing student meme submissions
winners_dir = "winners" # folder where results are saved (created automatically)
```

The color theme can also be adjusted here. The base palette is defined at the top; `BG`, `LINE_COLOR`, `SELECT`, and `TEXT` control the actual appearance.

---

## Preparing Images

Download student submissions from Canvas as a zip and extract them into a folder. The filenames Canvas generates (`lastnamefirst_userid_submissionid_originalname.ext`) are used as-is — no renaming needed. Late submissions (`lastnamefirst_LATE_userid_...`) work too.

Only image files (`.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.webp`) are loaded; anything else in the folder is ignored.

Byes are handled automatically. Any number of submissions works; the bracket rounds up to the next power of 2 and distributes byes randomly throughout the first round.

### Student names (optional roster)

Without a roster, each meme is labeled with the Canvas login from its filename (e.g. `Doejane`). To show real names (`Jane Doe`), put a roster CSV whose filename contains `roster` (e.g. `1050_f26_roster.csv`) in either `images_dir` or `winners_dir`. It needs these columns:

| Column | Example |
|--------|---------|
| `canvas_id` | `123456` |
| `name` | `Jane Doe` |
| `sortable_name` | `Doe, Jane` |

Rosters contain student data: they are gitignored (`*.csv`) and should never be committed.

### Combined entries

If two students submitted the same meme, keep one copy and rename it with both logins joined by ` + `:

```
doejane + smithjohn_123456_987654_meme.png
```

With a roster, it's labeled `Jane Doe & John Smith`. Move the original files to an unused folder so they aren't loaded.

---

## Running

```bash
uv run tournament.py
```

The app opens fullscreen. Matchups are randomized on every run.

---

## Controls

### Bracket view
| Key | Action |
|-----|--------|
| `←` `→` | Navigate between brackets within a round |
| `↑` `↓` | Move between rounds (toward or away from the final) |
| `Enter` | Open the selected bracket in battle mode |

### Battle screen
| Key | Action |
|-----|--------|
| `←` `→` | Select left or right competitor |
| `Enter` | Confirm winner and advance them to the next round |

### Screenshots
`Cmd+Shift+3` works in fullscreen (`Cmd+Shift+4` does not). As a backup, press `S` on any screen to save a screenshot to the run folder's `screenshots/` (see Output).

### Quitting
Close the window (`Cmd+Q` on macOS). Quitting early still saves the final four and any results determined so far.

### Resuming
Progress is saved to the run folder's `progress.json` after every match. If the app is closed or crashes mid-tournament, run it again and press `R` to resume where you left off, or `N` to start a new tournament (the old one won't be offered again). Resume is offered for the newest unfinished tournament that uses the same set of memes.

---

## Output

Each tournament gets its own folder inside `winners_dir`: `run_001/`, `run_002/`, and so on. The folder is created when the first match is played, so starting and quitting right away leaves nothing behind. It holds that tournament's progress, results, winner copies, and screenshots.

When the final battle is confirmed, the top 2 are saved to the run folder with the following filename prefixes:

| Prefix | Place |
|--------|-------|
| `WINNER_` | Champion |
| `RUNNERUP_` | Runner-up |

The final four are also copied (original filenames) when you quit, and `results.txt` lists the winner, runner-up, and final four by name:

```
Winner:     Jane Doe  (doejane_123456_..._meme.png)
Runner-up:  John Smith  (smithjohn_234567_..._meme.jpg)

Final four:
  ...
```

If you quit before the final, `results.txt` says the tournament isn't finished and lists the finalists and final four so far.
