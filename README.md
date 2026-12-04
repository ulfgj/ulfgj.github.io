# ulfgj.github.io

Personal website and blog for [ulf.gjerdingen](https://ulfgj.github.io), migrated from Jekyll to [Pelican](https://getpelican.com/) with a custom ported Lanyon theme.

## Requirements

- Python 3.10+
- Dependencies in `requirements.txt`

```bash
pip install -r requirements.txt
```

## Local Development

### Build local site
```bash
make html
# or
inv build
# or
pelican content -s pelicanconf.py
```

### Live reload & local preview
```bash
make devserver
# or
inv livereload
# opens http://localhost:8000 with auto-reload on file edits
```

## Creating New Posts

Use the new post task (replaces the old `rake post` command):

```bash
inv new-post --title "Your Post Title"
# or
make newpost TITLE="Your Post Title"
```

This creates a new dated Markdown file in `content/posts/` with pre-filled metadata.

### Square Thumbnails

Upload only the full-size image (e.g. `content/images/posts/my-photo.png`) and append `{.tn}` in Markdown to auto-generate a `112×112` square `_tn` thumbnail into `output/` at build time, linked to the full image in the lightbox:

```markdown
![Caption]({static}/images/posts/my-photo.png){.tn}
![Caption]({static}/images/posts/my-photo.png){.tn .tn-top}
```

## Production Build

```bash
make publish
# or
inv publish
# or
pelican content -o output -s publishconf.py
```

## Deployment

The site is automatically built and deployed to GitHub Pages via GitHub Actions upon pushing to the `master` branch (defined in `.github/workflows/deploy.yml`).

> **Note for GitHub Settings**:
> In repository **Settings** &rarr; **Pages** &rarr; **Build and deployment**, ensure **Source** is set to **GitHub Actions**.


## TODOs
- [ ] add some read info in the about section...
- [ ] fix rrs feed? in 2026... anyone?
- [ ] decide what to do with legacy photos. time for a full gallery with all colected ohotos in the world?