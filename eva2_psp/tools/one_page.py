"""Puts the page of the game into the page of the title, so that the site is one HTML file.

  python3 -I tools/one_page.py web/index.html <built index.html>

web/index.html is the title, with an empty <template id="game-page"> at its end. The linker writes the game's page
(psp-web-recomp/profile/web/shell.html with its program) as index.html into the folder of the site. This puts that one into
the template and writes the whole back under the same name. If the linker had nothing to do, the game's page is taken out
of the file made last time. start.js opens what is in the template as a frame; pages_build/make_pages.py uses split() and join().
"""
import re, sys

EMPTY = '<template id="game-page"></template>'
START, END = EMPTY[:EMPTY.index('</')], '</template>'


def split(page):
    """-> the title with its empty template, the page of the game"""
    before, start, rest = page.partition(START)
    game, end, after = rest.rpartition(END)
    if not start or not end:
        sys.exit('one_page: this page has no template for the game')
    return before + EMPTY + after, game


def join(title, game):
    if title.count(EMPTY) != 1:
        sys.exit('one_page: the title page needs %s once' % EMPTY)
    # These tags mean nothing inside a template, and there is to be only one end of the page (and one <title>).
    game = re.sub(r'<!doctype ?html[^>]*>|</?(?:html|head|body)(?:\s[^>]*)?>|<title>.*?</title>', '', game, flags=re.I | re.S)
    if '<template' in game:
        sys.exit('one_page: a template in the page of the game would end the one around it')
    return title.replace(EMPTY, START + game + END)


if __name__ == '__main__':
    title, built = sys.argv[1:]
    page = open(built, encoding='utf-8').read()
    game = split(page)[1] if START in page else page
    with open(built, 'w', encoding='utf-8') as f:
        f.write(join(open(title, encoding='utf-8').read(), game))
