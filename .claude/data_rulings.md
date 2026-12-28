# The owner's rulings on data

Decisions the owner made about what MaccabiPedia records and how. They are not measured facts
about the wiki (those are in `maccabipedia_data_edge_cases.md`); they are choices, and a session
cannot derive them. Read this before proposing or applying a data change.

Add a ruling the moment it is made, in the task's own PR, with its date and the case it came
from. One ruling per bullet. If a new ruling overrides an old one, replace the old one.

## Sources and proof

- **A book against a newspaper has no general winner.** It depends on which book, which paper
  and when. A collision goes to the owner with both sources named. (2026-12-22)
- **A printed book is a source a page can show**: `<title> (ספר), עמ' 162` in a כתבה slot, with the
  exact page, and the title as the book's cover has it. Read the footnotes: when they name papers that
  disagree, that is a collision. The book itself is never uploaded. A hand-kept list of games is not
  a book. (2026-12-27)
- **A game page needs a source of our own that states the score** before it is created.
  (2026-12-18)
- **Everything handed to the owner to decide carries press support**: at least one clipping that
  states the fact, with paper and date; two is better. A historian's word, a database or an
  inference alone is a lead, not a fix. (2026-12-11)
- **A big batch of additions from a new source is reviewed by the owner first.** Asked about 165
  article links at once: "I can't trust addition of such huge bulk, I need to review it."
  (2026-12-19)
- **A book is cited by name and page; a newspaper goes up as a clip.** "עיתונות אפשר להעלות, לספר
  אפשר לרפרנס (שם + עמ)." In a summary or an intro the citation is a footnote:
  `<ref>author, "title", עמ' N</ref>`. A field value that rests on a book names
  it in a כתבה slot (the ruling on printed books below). (2026-12-27)
- **A score is never changed on one newspaper.** Open the links already on the game page, and
  check the result against the halves and the players' points. (2026-12-19; a batch in 2026-09
  overwrote seven correct scores this way.)
- **A value goes up only with its source shown on the page**: a newspaper clip on that page (old
  or new paper), a link in one of its article slots, a printed book with its page in one of them, or the game's video on it (highlights, full
  game or fans video). A source only in a log or a row's notes
  does not count. When it cannot be shown (the slots are full), the owner's yes is recorded on
  the row. Whether such a link counts toward the one-or-two articles cap is not decided yet.
  (2026-12-26; 30 basketball pages got player stats whose source no page linked.)
- **A game's video settles a disputed score.** Check the page's video before asking anyone.
  (2026-11-21)
- **An empty kick-off time with two agreeing sources is filled without asking.** A disagreement,
  or a page that already has a time, is still the owner's call. (2026-12-21)
- **A goal minute that differs by exactly one is skipped.** Do not propose it or show it.
  (2026-12-18)
- **A shirt number goes in only when we are sure the player wore it in that game**, for example from
  the game's video. A web page that lists it is not enough, the club's own old site included: nobody
  knows where its number came from. (2026-12-28; 1,103 numbers from maccabi-tlv.nana.co.il refused.)
- **A blank substitution minute that a site and a newspaper both give goes in; one minute apart,
  the newspaper's minute.** A minute that only the site gives waits. Every such edit still needs its
  source on the game page. (2026-12-28) Later that day, for the 348 minutes still blank after that
  batch: only Maccabi's own players, and only where the newspaper and an article agree; the
  opponent's stay blank.
- **Who came off, came on or was booked: the reports of the time won over the club's current
  site** in all four games of 2001-05 where they disagreed. Each still went to the owner; bring the
  next one too, with every source quoted. (2026-12-28)

## Names and status

- **A name you are not sure of stays as the paper printed it** ("פוקס א'"), not mapped to the
  likeliest player. An unlinked name is an error someone can find later. (2026-11-21)
- **Nothing before 1928 is official.** Any competition before the football association was
  founded gets Official=לא, whatever it was called. (2026-12-15)
- **A title belongs to a season**: "אלופת עונת 2002/03", never "אלופת 2003". A cup final may be
  named by its year. (2026-12-14)
- **Kiryat Shmona**: the opponent is "הפועל קרית שמונה" before the 2000 merger and
  "עירוני קריית שמונה" from 2000. (2026-12-09)

- **Round numbers of an old league follow the original schedule, as far as it is known**, a
  postponed game included; the rest are numbered by date. (2026-12-27; football 1931/32, where
  only November's schedule was found in the press.)
- **The Tel Aviv city league of 1938 is a competition of its own**, `הליגה העירונית בתל אביב`,
  not a stage of the national league. Its return games (19.11.1938, 17.12.1938, 14.1.1939) counted
  for the national table too, so that table has games the wiki files only here. (2026-12-27)

## What goes on the wiki

- **A new game page goes up with its newspaper clips**, in the same job. No "המקור:" line in the
  summary; the linked clips are the source. (2026-12-10)
- **MaccabiPedia does not glorify other clubs.** Intros, summaries and posts tell Maccabi's part.
  Leave out who else won, even when the press supports it. (2026-12-15)
- **When the paper's report is the opponent's celebration, upload only the match box**
  (line-ups, ratings, scorers). (2026-12-18)
- **The celebration is one case of a wider one: a piece where content that is not about Maccabi
  takes most of the space.** Any such piece goes to the owner before it is uploaded. For the
  celebration, what you propose to them is the match box, as the ruling above says.
  (2026-12-22)
- **A story about our game written from the opponent's side** (their hotel, their ticket
  sales), where Maccabi is not the subject, in any paper: for a local opponent it is not
  uploaded. For a foreign opponent it goes up when the paper is old, and mostly not when it is
  recent. These cases are settled here, so the ask in the ruling above does not apply to them.
  (2026-12-22. The owner's words: "for local opponent - don't upload. for global - if it's
  old - upload, if it's new - not sure, mostly not". Readings that are not his: "local" is an
  Israeli club; "old" is before 2000, as in the old-international tier; for a recent paper,
  leave the story out, and ask him about one you think is worth it.)
- **Every text readers will see goes through the owner before it is uploaded**, shown next to its
  source. Clips that support an approved fix do not need this. (2026-12-21)
- **A photo whose owner is unknown goes up with no credit line.** Add one if the owner gets in
  touch. (2026-12-14)
- **A second video is compared by length with the ones already on the page** before it is
  proposed; equal length is a duplicate. (2026-12-10)
- **A clip of a single goal by the opponent is not proposed.** A clip of a Maccabi goal counts.
  (2026-12-22)
- **Outside articles: one per player, season and game, two at most.** A "do not add" reason
  names what is wrong with that piece. (2026-12-21)
- **No links on the wiki to private people's posts, profiles or albums** on Facebook, TikTok or any
  other social network, also when the post is in a public group. Such a post is a lead: a fact from
  it goes up only when a newspaper or an official source confirms it, and a photo from it is asked
  about first. The link does not go into this repo either, which is public: it is kept for research
  in the private table on the Drive that the `add-source` skill names. (2026-12-25)
