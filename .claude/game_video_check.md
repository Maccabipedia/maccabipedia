# Checking a fact in a game's video

Use this when a rule says "check the game's video" (`CLAUDE.md` 0.2): the final score, who
scored, or when. It takes a few minutes per game. Work in the scratch folder, and never upload or
publish what you download.

## 1. Get the video

1. **Our Drive copy first.** Many old football highlights are there, by season, competition and
   round: `$MACCABIPEDIA_GOOGLE_DRIVE_ROOT/מכביפדיה_ראשי/וידאו/כדורגל/עונות/עונת 2005-06/ליגה לאומית/מחזור 6/`
   (the variable is the local mount of the shared Drive and may be unset; the layout is in
   `.claude/maccabipedia_youtube_channel.md`). Copy the file to scratch. The
   score in a file name can be written either way round, so it proves nothing.
2. **No copy? The link on the game page:**
   `uvx yt-dlp@latest -f "bv*[height<=720]/b[height<=720]" -o "game.%(ext)s" "<url>"`
   YouTube sometimes answers `Sign in to confirm you're not a bot` or 403. Do not use anybody's
   browser login or cookies to get past it. Answer "cannot check: YouTube refused the download".

Check it is the right game before reading anything: the teams in the score box, the shirts, the
season's sponsor. A page can carry the wrong video.

## 2. Look at the whole video on one sheet

One frame every 6 seconds, with its time, 30 frames to a picture:

    ffmpeg -v error -y -i game.webm -vf "fps=1/6,scale=320:-2,drawtext=text='%{pts\:hms}':fontsize=20:fontcolor=yellow:box=1:boxcolor=black:x=4:y=h-24,tile=5x6" -q:v 4 sheet%d.jpg

Open the sheets with Read. Look for the score box, goal captions (scorer and minute) and a closing
caption. For a full match take a frame a minute (`fps=1/60`), then go closer where the score changes.

## 3. Read the score box

Cut out the corner it sits in and enlarge it (`crop=width:height:x:y`):

    ffmpeg -v error -y -i game.webm -vf "fps=1/8,crop=240:50:0:0,scale=480:-2:flags=lanczos,drawtext=text='%{pts\:hms}':fontsize=18:fontcolor=yellow:box=1:boxcolor=black:x=300:y=h-24,tile=3x9" -q:v 2 box.jpg

Follow it from start to end: every goal should move it by one.

## 4. Look closely at one moment

One frame a second, 14 seconds from 1:00:

    ffmpeg -v error -y -ss 60 -t 14 -i game.webm -vf "fps=1,scale=400:-2,tile=5x3" -q:v 3 goal.jpg

## What counts as proof

| Question | Proof | Not proof |
|---|---|---|
| Final score | the closing caption, or the score box near 90:00 with no goal after it | one goal caption; the last score in highlights that stop early; the file name or video title |
| Scorer | a caption with the name, or the shirt number or name of the player seen putting the ball in | the player in the close-up afterwards |
| Minute | the match clock when the ball goes in, plus one (15:04 is minute 16) | the time in the video; the clock when the box changes, which is seconds later |

A minute that is one off from the wiki is not an error: sources count differently. Leave it.

## Traps seen in the trial

- **A TV caption can be wrong.** In the 3:0 win of 22.10.2005 the caption for the third goal says
  2:0. The score box says 3:0. Read both.
- **The celebration shows other players.** After the second goal of 26.2.2011 the readable shirt
  is BUZAGLO 11. The wiki has the goal as Colautti's, number 24.
- **Hebrew scores are written in both orders.** Take each number from beside its team's name.

## When to answer "cannot check"

- the video will not download, or it is another game
- no score box, caption or readable number shows the fact
- the video ends before the final whistle and the question is the final score
- you would be naming a player by face or build

Say which one it was. Never turn it into a yes.

## What to write in the row

The video link, the time in it, and what is seen there: `3:04, score box 91:10, Maccabi 3
Hapoel Petah Tikva 0`. A score change still needs the other sources too (`CLAUDE.md` 0.1).
