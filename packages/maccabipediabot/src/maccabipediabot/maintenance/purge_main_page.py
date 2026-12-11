"""Purge the pages that show live game data, so their stored render catches up with new games.

MediaWiki re-renders a page only when it is edited or purged; these pages query the game records
while rendering, so without a purge they keep the numbers of their last render.
"""
import logging

import pywikibot as pw

from maccabipediabot.common.wiki_login import get_site

logging.basicConfig(format='%(asctime)s : %(levelname)s : %(message)s', level=logging.INFO)

PAGE_TITLES = [
    "עמוד ראשי",
    # Module:Dynasties counts each family's games from the records.
    "שושלות מכביסטיות",
]


def purge_pages() -> None:
    site = get_site()
    failed = []
    for title in PAGE_TITLES:
        page = pw.Page(site, title)
        logging.info(f'Purging page: {page.title()}')
        if not page.purge():
            failed.append(title)
    # One page failing still lets the others refresh; the run fails afterwards so the alert fires.
    if failed:
        raise RuntimeError(f'Failed to purge {", ".join(failed)}')
    logging.info('Purge successful')


if __name__ == '__main__':
    purge_pages()
