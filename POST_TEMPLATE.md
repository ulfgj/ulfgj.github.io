# Blog Post Markup Template & Snippets

Copy-paste snippets for posts in `content/posts/`.  
*(This file lives outside `content/`, so Pelican will never publish it.)*

---

## Frontmatter

```markdown
Title: Post Title
Date: YYYY-MM-DD HH:MM:SS
Slug: post-slug
Category: blog
Tags:
```

> Add `Status: draft` to keep a post out of the live feed while working on it (rendered to `/drafts/<slug>.html`).

---

## Images

Put post images in `content/images/posts/`.

### Standard image
```markdown
![Alt text]({static}/images/posts/filename.png)
```

### Image with caption
Adding a `"caption"` title wraps the image in `<figure class="post-figure">` with a `<figcaption>` (via `plugins/image_captions`):
```markdown
![Alt text]({static}/images/posts/filename.png "Caption text below the image")
```

### Auto-generated square thumbnail (with lightbox)
Upload only the full-size image — `plugins/thumbnails` generates a `112×112` `_tn` square into `output/` at build time and links it to the lightbox:

```markdown
![Alt text]({static}/images/posts/filename.png){.tn}
```

Top-cropped (useful for tall screenshots like chat logs):
```markdown
![Alt text]({static}/images/posts/filename.png){.tn .tn-top}
```

With a custom lightbox caption:
```markdown
![Alt text]({static}/images/posts/filename.png "Lightbox caption"){.tn}
```

Inline next to text:
```markdown
see full chat: ![Full chat]({static}/images/posts/filename.png){.tn .tn-top}
```

---

## YouTube Embed

Responsive 16:9 container (`.video-container` in `custom.css`). Replace `VIDEO_ID` with the ID from `youtube.com/watch?v=VIDEO_ID`:

```html
<div class="video-container">
  <iframe
    src="https://www.youtube.com/embed/VIDEO_ID"
    title="YouTube video player"
    frameborder="0"
    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
    allowfullscreen>
  </iframe>
</div>
```

---

## Links & Text

External `http://` / `https://` links automatically open in a new tab (`target="_blank" rel="noopener noreferrer"` via `plugins/external_links`):

```markdown
[Link text](https://example.com)
```

Soft line break (two trailing spaces at the end of a line):
```markdown
first line  
second line
```

Headings, quote, and code block:
```markdown
## Section heading

### Subheading

> Blockquote text

```python
print("hello")
```
```
