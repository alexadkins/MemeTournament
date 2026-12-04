import pygame
import sys, os, shutil, math, random, csv, glob, re, json, time
from bracket import Bracket

from settings import *

# Optional course/semester argument overrides settings.py:
#   uv run tournament.py 1050_s27  ->  1050_s27_images/ (or 1050_s27_imgs/) and 1050_s27_winners/
if len(sys.argv) > 1:
    prefix = sys.argv[1].rstrip("/")
    for suffix in ("_images", "_imgs"):
        if os.path.isdir(prefix + suffix):
            images_dir = prefix + suffix
            break
    else:
        sys.exit(f"No images folder for '{prefix}' (looked for {prefix}_images/ and {prefix}_imgs/)")
    winners_dir = prefix + "_winners"
if not os.path.isdir(images_dir):
    sys.exit(f"Images folder '{images_dir}' not found. Set images_dir in settings.py or pass a course prefix.")
print(f"Images: {images_dir}/   Winners: {winners_dir}/")

os.makedirs(winners_dir, exist_ok=True)


# Initialize Pygame
pygame.init()
surface = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
SCREEN_WIDTH = surface.get_width()
SCREEN_HEIGHT = surface.get_height()
pygame.display.set_caption("Meme Tournament")

# Set the font and font size
font = pygame.font.Font(None, 30)
winner_font = pygame.font.Font(None, 120)


# Map Canvas user ID -> display name from a roster CSV (any *roster*.csv in winners/images dir)
roster_names = {}
for roster_path in glob.glob(winners_dir + "/*roster*.csv") + glob.glob(images_dir + "/*roster*.csv"):
    with open(roster_path, newline="") as f:
        for row in csv.DictReader(f):
            roster_names[row["canvas_id"]] = row["name"]
            # Canvas filename prefix: sortable name lowercased, letters only ("Doe, Jane" -> "doejane")
            roster_names[re.sub(r"[^a-z]", "", row["sortable_name"].lower())] = row["name"]

def display_name(fn):
    # Canvas filenames: login[_LATE]_canvasid_submissionid_original.ext
    parts = os.path.basename(fn).split("_")
    # Combined entries: "studentone + studenttwo_<id>_..." -> "Name One & Name Two"
    logins = parts[0].split(" + ")
    if len(logins) > 1 and all(l in roster_names for l in logins):
        return " & ".join(roster_names[l] for l in logins)
    canvas_id = next((p for p in parts[1:] if p.isdigit()), None)
    if canvas_id in roster_names:
        return roster_names[canvas_id]
    return parts[0].title()

# Load images
path = "."
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
filenames = next(os.walk("./" + images_dir), (None, None, []))[2]
filenames = [fn for fn in filenames if fn.lower().endswith(IMAGE_EXTS)]  # skips .DS_Store, roster CSV, etc.
filenames = ["./" + images_dir + "/" + fn for fn in filenames]
for path in filenames:
    # print(path)
    pygame.image.load(path)
images = [pygame.image.load(path) for path in filenames]

image_by_name = {os.path.basename(fn): (img, fn) for img, fn in zip(images, filenames)}

n_competitors = len(images)
n_slots = 2 ** math.ceil(math.log2(n_competitors)) if n_competitors > 1 else 2
n_byes = n_slots - n_competitors
n_competitions = n_slots // 2
# At most one bye per first-round bracket: two byes in one bracket would leave
# an empty slot in round 2 and strand the meme waiting there.
competitors = list(zip(images, filenames))
random.shuffle(competitors)
n_full = n_competitions - n_byes  # brackets with two real memes
first_round = [competitors[2*i:2*i + 2] for i in range(n_full)]
first_round += [[c, (None, None)] for c in competitors[2*n_full:]]
random.shuffle(first_round)
for pair in first_round:
    random.shuffle(pair)  # bye on either side
images = [img for pair in first_round for img, _ in pair]
filenames = [fn for pair in first_round for _, fn in pair]
print(f"{n_competitors} competitors, {n_byes} byes, {n_competitions} first-round brackets")
battle_screen = False
selected_image = "left"
chosen_image = None
chosen_file = None
tournament_winner = None
tournament_winner_fn = None

# ---- Per-run output folders and progress saving / resuming ----
# Each tournament gets its own folder (winners_dir/run_001, run_002, ...) for its progress,
# results, winner copies, and screenshots. The folder is created on first write.
progress = None
run_dir = None

def existing_run_dirs():
    return sorted(d for d in glob.glob(f"{winners_dir}/run_[0-9][0-9][0-9]") if os.path.isdir(d))

def next_run_dir():
    numbers = [int(d[-3:]) for d in existing_run_dirs()]
    return f"{winners_dir}/run_{max(numbers, default=0) + 1:03d}"

def save_progress():
    os.makedirs(run_dir, exist_ok=True)
    with open(f"{run_dir}/progress.json", "w") as f:
        json.dump(progress, f, indent=1)

def load_saved_progress():
    # Newest unfinished run using exactly the current memes: (progress, run folder), else (None, None)
    for d in reversed(existing_run_dirs()):
        try:
            with open(f"{d}/progress.json") as f:
                saved = json.load(f)
        except (OSError, ValueError):
            continue
        if saved.get("finished") or saved.get("abandoned"):
            continue
        saved_names = [n for n in saved.get("first_round", []) if n]
        if len(saved.get("first_round", [])) == n_slots and sorted(saved_names) == sorted(image_by_name):
            return saved, d
    return None, None

def ask_resume(n_played):
    lines = [f"An unfinished tournament was saved ({n_played} matches played).",
             "Press R to resume it, or N to start a new one."]
    while True:
        surface.fill(BG)
        for i, line in enumerate(lines):
            text = font.render(line, True, TEXT)
            surface.blit(text, text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + i * 40 - 20)))
        pygame.display.flip()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_r, pygame.K_n):
                return event.key == pygame.K_r

saved, saved_dir = load_saved_progress()
if saved and ask_resume(len(saved["matches"])):
    progress, run_dir = saved, saved_dir
    images = [image_by_name[n][0] if n else None for n in progress["first_round"]]
    filenames = [image_by_name[n][1] if n else None for n in progress["first_round"]]
    print(f"Resuming saved tournament ({len(progress['matches'])} matches played)")
else:
    if saved:  # declined: don't offer that run again
        saved["abandoned"] = True
        with open(f"{saved_dir}/progress.json", "w") as f:
            json.dump(saved, f, indent=1)
    run_dir = next_run_dir()
    progress = {"first_round": [os.path.basename(fn) if fn else None for fn in filenames],
                "matches": [], "finished": False}
print(f"Results for this tournament go to {run_dir}/")

def advance(bracket, bracket_index, winner_fn):
    # Move a match winner into the next round; returns True if this was the final
    if not hasattr(bracket, "next_bracket"):
        return True
    img = image_by_name[os.path.basename(winner_fn)][0]
    if bracket_index % 2 == 0:
        bracket.next_bracket.meme1, bracket.next_bracket.meme1_fn = img, winner_fn
    else:
        bracket.next_bracket.meme2, bracket.next_bracket.meme2_fn = img, winner_fn
    return False

Bracket.initialize_brackets(n_competitions, SCREEN_WIDTH, SCREEN_HEIGHT)
Bracket.set_bracket_memes(images, filenames)

for i, bracket in enumerate(Bracket.round_brackets[1]):
    if bracket.meme1 is None and bracket.meme2 is not None:
        winner, winner_fn = bracket.meme2, bracket.meme2_fn
    elif bracket.meme2 is None and bracket.meme1 is not None:
        winner, winner_fn = bracket.meme1, bracket.meme1_fn
    else:
        continue
    try:
        if i % 2 == 0:
            bracket.next_bracket.meme1 = winner
            bracket.next_bracket.meme1_fn = winner_fn
        else:
            bracket.next_bracket.meme2 = winner
            bracket.next_bracket.meme2_fn = winner_fn
    except AttributeError:
        pass

# Replay matches from saved progress, in the order they were played
for bracket_index, winner_name in progress["matches"]:
    advance(Bracket.brackets[bracket_index], bracket_index, image_by_name[winner_name][1])

take_screenshot = False
screenshot_notice = ("", 0)  # (message, time shown until)

prev_bracket = -1
selected_bracket = 0
current_bracket = Bracket.brackets[0]
current_bracket.selected = True

def find_bracket_location(bracket):
    for round_i, brackets in Bracket.round_brackets.items():
        for bracket_i, b in enumerate(brackets):
            if b is bracket:
                return round_i, bracket_i
    return None, None

BATTLE_LABEL_AREA = 60  # pixels reserved at bottom for name labels
BATTLE_SELECT_PAD = 10  # selection border thickness; image shrinks by this much on each side

def resize_image(pygame_image):
    original_width = pygame_image.get_width()
    original_height = pygame_image.get_height()

    aspect_ratio = original_width / original_height

    max_width = SCREEN_WIDTH // 2 - BATTLE_SELECT_PAD * 2
    new_width = max_width
    new_height = int(new_width / aspect_ratio)

    max_height = SCREEN_HEIGHT - BATTLE_LABEL_AREA - BATTLE_SELECT_PAD * 2
    if new_height > max_height:
        new_height = max_height
        new_width = int(aspect_ratio * new_height)

    return new_width, new_height

def save_top_two(final_bracket, winner_fn):
    second_fn = final_bracket.meme2_fn if winner_fn == final_bracket.meme1_fn else final_bracket.meme1_fn
    for prefix, fn in [('WINNER', winner_fn), ('RUNNERUP', second_fn)]:
        if fn:
            base = fn.split("/")[-1]
            os.makedirs(run_dir, exist_ok=True)
            shutil.copyfile(fn, f"{run_dir}/{prefix}_{base}")
            print(f"{prefix}: {base}")
    write_results(winner_fn)

def write_results(winner_fn=None):
    # Human-readable results (real names) in the run folder's results.txt
    rounds = sorted(Bracket.round_brackets)
    final = Bracket.round_brackets[rounds[-1]][0]
    semis = Bracket.round_brackets[rounds[-2]] if len(rounds) > 1 else []
    entry = lambda fn: f"{display_name(fn)}  ({os.path.basename(fn)})"
    lines = []
    if winner_fn:
        runner_up = final.meme2_fn if winner_fn == final.meme1_fn else final.meme1_fn
        lines.append(f"Winner:     {entry(winner_fn)}")
        if runner_up:
            lines.append(f"Runner-up:  {entry(runner_up)}")
    else:
        lines.append("Tournament not finished.")
        finalists = [fn for fn in (final.meme1_fn, final.meme2_fn) if fn]
        if finalists:
            lines.append("Finalists:")
            lines += [f"  {entry(fn)}" for fn in finalists]
    final_four = [fn for b in semis for fn in (b.meme1_fn, b.meme2_fn) if fn]
    if final_four:
        lines.append("")
        lines.append("Final four:")
        lines += [f"  {entry(fn)}" for fn in final_four]
    os.makedirs(run_dir, exist_ok=True)
    with open(f"{run_dir}/results.txt", "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Results saved to {run_dir}/results.txt")

def output_last_filenames():
    print("Final 4:")
    rounds = sorted(Bracket.round_brackets)
    semis = Bracket.round_brackets[rounds[-2]] if len(rounds) > 1 else []
    for semi in semis:
        for fn in (semi.meme1_fn, semi.meme2_fn):
            if fn:
                print(fn)
                os.makedirs(run_dir, exist_ok=True)
                shutil.copyfile(fn, run_dir + "/" + fn.split("/")[-1])


# Main game loop
while True:
    # try:
    surface.fill(BG)
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            if progress["matches"]:  # nothing to save if no match was played
                output_last_filenames()
                write_results(tournament_winner_fn)
            pygame.quit()
            sys.exit()
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_s:
                take_screenshot = True
            if event.key == pygame.K_RETURN:
                if battle_screen: 
                    progress["matches"].append([selected_bracket, os.path.basename(chosen_file)])
                    if advance(current_bracket, selected_bracket, chosen_file):
                        tournament_winner = image_by_name[os.path.basename(chosen_file)][0]
                        tournament_winner_fn = chosen_file
                        progress["finished"] = True
                        save_top_two(current_bracket, chosen_file)
                    save_progress()

                    # Switch to tournament screen
                    battle_screen = False
                else:
                    if current_bracket.meme1 is not None and current_bracket.meme2 is not None:
                        battle_screen = True

            if battle_screen:
                if event.key == pygame.K_LEFT:
                    selected_image = "left"
                elif event.key == pygame.K_RIGHT:
                    selected_image = "right"

            elif not battle_screen:
                if event.key == pygame.K_LEFT:
                    prev_bracket = selected_bracket
                    selected_bracket -= 1
                elif event.key == pygame.K_RIGHT:
                    prev_bracket = selected_bracket
                    selected_bracket += 1
                elif event.key in (pygame.K_UP, pygame.K_DOWN):
                    round_i, bracket_i = find_bracket_location(current_bracket)
                    if round_i is not None:
                        is_final = not hasattr(current_bracket, 'next_bracket')
                        if is_final:
                            target_round = round_i - 1
                            target_index = 0 if event.key == pygame.K_UP else 1
                        elif current_bracket.upways:
                            if event.key == pygame.K_DOWN:
                                target_round, target_index = round_i + 1, bracket_i // 2
                            else:
                                target_round, target_index = round_i - 1, bracket_i * 2
                        else:
                            if event.key == pygame.K_UP:
                                target_round, target_index = round_i + 1, bracket_i // 2
                            else:
                                target_round, target_index = round_i - 1, bracket_i * 2
                        if target_round in Bracket.round_brackets:
                            rbs = Bracket.round_brackets[target_round]
                            target_index = max(0, min(target_index, len(rbs) - 1))
                            target_bracket = rbs[target_index]
                            new_index = Bracket.brackets.index(target_bracket)
                            Bracket.update_current_bracket(selected_bracket, new_index)
                            prev_bracket = selected_bracket
                            selected_bracket = new_index
                            current_bracket = Bracket.current_bracket

                if event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    selected_bracket = max(0, min(selected_bracket, len(Bracket.brackets) - 1))
                    Bracket.update_current_bracket(prev_bracket, selected_bracket)
                    current_bracket = Bracket.current_bracket

    if battle_screen:
        # Draw battle screen
        # Resize images, preserve aspect ratio
        if current_bracket.meme1 != None and current_bracket.meme2 != None:
            meme1 = pygame.transform.scale(current_bracket.meme1, resize_image(current_bracket.meme1))
            meme2 = pygame.transform.scale(current_bracket.meme2, resize_image(current_bracket.meme2))
            meme1_fn = current_bracket.meme1_fn
            meme2_fn = current_bracket.meme2_fn

            usable_mid = (SCREEN_HEIGHT - BATTLE_LABEL_AREA) // 2
            left_image_rect = meme1.get_rect(center=(SCREEN_WIDTH // 4, usable_mid))
            right_image_rect = meme2.get_rect(center=(SCREEN_WIDTH * 3 // 4, usable_mid))

            # Draw images with outlines
            surface.blit(meme1, left_image_rect)
            surface.blit(meme2, right_image_rect)

            # Display image names
            meme1_text = display_name(meme1_fn)
            meme2_text = display_name(meme2_fn)

            # Render the left and right titles
            left_title_surface = font.render(meme1_text, True, TEXT)
            right_title_surface = font.render(meme2_text, True, TEXT)

            # Get the dimensions of the title surfaces
            left_title_width, left_title_height = left_title_surface.get_size()
            right_title_width, right_title_height = right_title_surface.get_size()


            # Draw the left and right titles on the screen
            surface.blit(left_title_surface, ((SCREEN_WIDTH // 4) - (left_title_width // 2), SCREEN_HEIGHT - left_title_height))
            surface.blit(right_title_surface, ((SCREEN_WIDTH * 3 // 4) - (right_title_width // 2), SCREEN_HEIGHT - right_title_height))



            if selected_image == "left":
                pygame.draw.rect(surface, SELECT, left_image_rect.inflate(BATTLE_SELECT_PAD * 2, BATTLE_SELECT_PAD * 2), BATTLE_SELECT_PAD)
                chosen_image = meme1
                chosen_file = meme1_fn
            elif selected_image == "right":
                pygame.draw.rect(surface, SELECT, right_image_rect.inflate(BATTLE_SELECT_PAD * 2, BATTLE_SELECT_PAD * 2), BATTLE_SELECT_PAD)
                chosen_image = meme2
                chosen_file = meme2_fn
    
    elif not battle_screen:
        Bracket.draw_brackets(surface)
        if tournament_winner is not None:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 200))
            surface.blit(overlay, (0, 0))

            heading = winner_font.render("WINNER!", True, SELECT)
            heading_rect = heading.get_rect(center=(SCREEN_WIDTH // 2, 70))
            surface.blit(heading, heading_rect)

            margin = heading_rect.bottom + 20
            max_h = SCREEN_HEIGHT - margin - 60
            orig_w, orig_h = tournament_winner.get_width(), tournament_winner.get_height()
            aspect = orig_w / orig_h
            w = min(SCREEN_WIDTH, int(max_h * aspect))
            h = min(max_h, int(SCREEN_WIDTH / aspect))
            winner_scaled = pygame.transform.scale(tournament_winner, (w, h))
            winner_rect = winner_scaled.get_rect(center=(SCREEN_WIDTH // 2, margin + h // 2))
            surface.blit(winner_scaled, winner_rect)

            winner_name = display_name(tournament_winner_fn)
            name_surf = font.render(winner_name, True, TEXT)
            surface.blit(name_surf, name_surf.get_rect(center=(SCREEN_WIDTH // 2, winner_rect.bottom + 25)))

    # Screenshot (S key): saved before the notice is drawn, so the notice isn't in the image
    if take_screenshot:
        take_screenshot = False
        shot_dir = f"{run_dir}/screenshots"
        os.makedirs(shot_dir, exist_ok=True)
        shot_path = f"{shot_dir}/screenshot_{time.strftime('%Y-%m-%d_%H-%M-%S')}_{int(time.time() * 1000) % 1000:03d}.png"
        pygame.image.save(surface, shot_path)
        print(f"Screenshot saved: {shot_path}")
        screenshot_notice = (f"Screenshot saved to {shot_dir}", time.time() + 2)
    if time.time() < screenshot_notice[1]:
        notice = font.render(screenshot_notice[0], True, TEXT)
        notice_rect = notice.get_rect(bottomright=(SCREEN_WIDTH - 15, SCREEN_HEIGHT - 15))
        pygame.draw.rect(surface, BG, notice_rect.inflate(16, 10))
        surface.blit(notice, notice_rect)

    pygame.display.flip()
