"""MkDocs hooks for the site build.

The README links to the published site. That line is useful on GitHub,
but on the site itself it would link to the page you are already on,
so it is dropped from the home page here.
"""


def on_page_markdown(markdown, page, config, files):
    if page.file.src_uri != "README.md" or not config.site_url:
        return markdown
    site_url = config.site_url.rstrip("/")
    lines = markdown.splitlines(keepends=True)
    kept = [line for line in lines if f"]({site_url}" not in line]
    return "".join(kept)
