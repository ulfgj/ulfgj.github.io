"""
Pelican plugin that transforms Markdown images with title attributes:
  ![Alt text](path/to/img.png "Caption text")
into:
  <figure class="post-figure">
    <img alt="Alt text" src="path/to/img.png" />
    <figcaption>Caption text</figcaption>
  </figure>
"""
import re
from pelican import signals


def process_image_captions(content_object):
    if not content_object or not getattr(content_object, "_content", None):
        return

    pattern = re.compile(
        r'<p>\s*(<a[^>]*>\s*)?<img\s+([^>]*?)title=([\"\'])(.*?)\3([^>]*?)/?>(\s*</a>)?\s*</p>',
        re.DOTALL
    )

    def replace(m):
        link_open = m.group(1) or ""
        pre_title = m.group(2) or ""
        caption = m.group(4) or ""
        post_title = m.group(5) or ""
        link_close = m.group(6) or ""

        # Remove the title attribute from the <img> so it doesn't show as a redundant browser tooltip
        img_tag = f"<img {pre_title}{post_title}/>".strip()
        img_tag = re.sub(r"\s+", " ", img_tag)

        return (
            f'<figure class="post-figure">'
            f"{link_open}{img_tag}{link_close}"
            f"<figcaption>{caption}</figcaption>"
            f"</figure>"
        )

    content_object._content = pattern.sub(replace, content_object._content)


def register():
    # Run before external_links or other content filters
    signals.content_object_init.connect(process_image_captions)
