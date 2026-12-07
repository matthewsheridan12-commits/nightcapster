# Sample pages for the doc watch tests

These pages are written for the tests. They are not copies of any real site. They imitate the
things real documentation and news pages do that could set off a false alarm: scripts with a
different token on every load, navigation, cookie and newsletter boxes, "last updated" lines,
relative times, comment counts and lists of related articles.

- `docs-load-1.html` and `docs-load-2.html`: the same documentation page read twice. The text of
  the document is identical; everything around it differs. The watch must see no change.
- `docs-edited.html`: the same page after one sentence of the document was edited. The watch
  must see a change.
- `article-load-1.html` and `article-load-2.html`: the same news article read twice.
- `article-updated.html`: the article after the outlet added an update paragraph.
- `app-shell.html`: a page that shows nothing without JavaScript. The watch must say it cannot
  read it, not record an empty page.
