"""Write one retag to the wiki: shared by retag_moved_media and move_game_page."""
import logging
import time

import pywikibot as pw

from maccabipediabot.maintenance.media_links.tags import find_game_tags, retag

logger = logging.getLogger(__name__)

# The host answers 508 when saves come back to back.
SAVE_PAUSE_SECONDS = 3


def retag_page(site: pw.Site, title: str, old_title: str, new_title: str, *, summary: str, dry_run: bool,
               keep_links: bool = False) -> bool:
    """Point ``title``'s tags for ``old_title`` at ``new_title``. Returns True if it changed
    (or would change, in a dry run).

    Reads the page fresh, so a tag someone already fixed is left alone. After saving it
    reads the page again and checks the tag landed, because a read right after a save
    can return the old text.
    """
    page = pw.Page(site, title)
    text = page.text
    new_text, count = retag(text, old_title, new_title, keep_links=keep_links)
    if not count:
        logger.info("No tag names the old title, left alone: %s", title)
        return False
    logger.info("%s: %d tag(s) %s -> %s", title, count, old_title, new_title)
    pw.showDiff(text, new_text)
    if dry_run:
        return True
    page.text = new_text
    page.save(summary=summary, minor=True, bot=True)
    time.sleep(SAVE_PAUSE_SECONDS)
    fresh = pw.Page(site, title).get(force=True)
    # What must be gone: tags still naming the old title, or (when only the spelling
    # was fixed) still written the broken way.
    left = [t for t in find_game_tags(fresh) if t.title == old_title and (old_title != new_title or t.malformed)]
    if left or new_title not in fresh:
        raise RuntimeError(f"Saved {title} but the page still does not name {new_title}; stopping")
    return True
