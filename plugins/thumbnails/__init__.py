"""
Pelican plugin that generates square `_tn` thumbnails at build time into `output/`.

Supports two Markdown authoring styles without requiring a separate `_tn` file in `content/`:

1. Shorthand (using Markdown `attr_list`, enabled via `markdown.extensions.extra`):
     ![Full chat]({static}/images/posts/first-chat-gpt-chat.png){.tn}
     ![Full chat]({static}/images/posts/first-chat-gpt-chat.png "Caption"){.tn .tn-top}

   Rewrites the `<img>` into `<a href="full"><img src="..._tn.ext" ...></a>` so the
   existing `_tn` CSS and lightbox work seamlessly.

2. Classic linked `_tn` syntax:
     [![Full chat]({static}/images/posts/foo_tn.png)]({static}/images/posts/foo.png)

   If `foo_tn.png` already exists in `content/`, it is left untouched (preserving all
   legacy album thumbnails). If it is missing, it is generated from `foo.png` into `output/`.
"""
from __future__ import annotations

import logging
import os
import re
from typing import Any

from pelican import signals
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

DEFAULT_THUMBNAIL_SIZE: tuple[int, int] = (112, 112)
DEFAULT_THUMBNAIL_QUALITY: int = 85

# Maps thumb_rel_path -> (src_abs_path, centering)
_pending_thumbnails: dict[str, tuple[str, tuple[float, float]]] = {}

_CLASSIC_LINK_RE = re.compile(
    r'(<a\s+[^>]*?href=(["\'])\{static\}(/images/[^"\']+)\2[^>]*>\s*)'
    r'(<img\s+[^>]*?src=(["\'])\{static\}(/images/[^"\']+_tn\.[^"\']+)\5[^>]*?/?>)'
    r'(\s*</a>)',
    re.IGNORECASE | re.DOTALL,
)

_IMG_TAG_RE = re.compile(r'<img\s+([^>]*?)/?>', re.IGNORECASE | re.DOTALL)
_CLASS_ATTR_RE = re.compile(r'\bclass=(["\'])(.*?)\1', re.IGNORECASE | re.DOTALL)
_SRC_STATIC_RE = re.compile(
    r'\bsrc=(["\'])\{static\}(/images/[^"\']+)\1',
    re.IGNORECASE,
)
_TITLE_ATTR_RE = re.compile(r'\s*\btitle=(["\'])(.*?)\1', re.IGNORECASE | re.DOTALL)


def _thumb_rel_path(src_rel: str) -> str:
    base, ext = os.path.splitext(src_rel)
    if base.endswith("_tn"):
        return src_rel
    return f"{base}_tn{ext}"


def _build_url(siteurl: str, rel_path: str) -> str:
    rel = rel_path.lstrip("/")
    base = siteurl.rstrip("/")
    return f"{base}/{rel}" if base else f"/{rel}"


def _is_inside_anchor(html: str, pos: int) -> bool:
    last_open = html.rfind("<a ", 0, pos)
    last_open_gt = html.rfind("<a>", 0, pos)
    open_idx = max(last_open, last_open_gt)
    if open_idx == -1:
        return False
    last_close = html.rfind("</a>", 0, pos)
    return open_idx > last_close


def _reset_queue(*_args: Any, **_kwargs: Any) -> None:
    _pending_thumbnails.clear()


def process_thumbnails(content_object: Any) -> None:
    if not content_object or not getattr(content_object, "_content", None):
        return

    settings = content_object.settings
    content_path = settings.get("PATH", "content")
    siteurl = settings.get("SITEURL", "")
    html: str = content_object._content

    # 1. Classic linked `_tn` syntax where the `_tn` file does not exist in content/
    def replace_classic(match: re.Match[str]) -> str:
        open_a = match.group(1)
        full_rel = match.group(3).lstrip("/")
        img_tag = match.group(4)
        quote = match.group(5)
        thumb_rel = match.group(6).lstrip("/")
        close_a = match.group(7)

        thumb_abs = os.path.join(content_path, thumb_rel)
        if os.path.isfile(thumb_abs):
            # Legacy thumbnail already exists in content/ — leave untouched
            return match.group(0)

        full_abs = os.path.join(content_path, full_rel)
        if not os.path.isfile(full_abs):
            return match.group(0)

        _pending_thumbnails[thumb_rel] = (full_abs, (0.5, 0.5))
        thumb_url = _build_url(siteurl, thumb_rel)
        new_img = img_tag.replace(
            f"src={quote}{{static}}/{thumb_rel}{quote}",
            f"src={quote}{thumb_url}{quote}",
            1,
        )
        return f"{open_a}{new_img}{close_a}"

    html = _CLASSIC_LINK_RE.sub(replace_classic, html)

    # 2. Shorthand `{.tn}` (and optional `{.tn-top}`) on standalone <img> tags
    def replace_shorthand(match: re.Match[str]) -> str:
        if _is_inside_anchor(html, match.start()):
            return match.group(0)

        attrs = match.group(1)
        class_match = _CLASS_ATTR_RE.search(attrs)
        if not class_match:
            return match.group(0)

        classes = class_match.group(2).split()
        if "tn" not in classes:
            return match.group(0)

        src_match = _SRC_STATIC_RE.search(attrs)
        if not src_match:
            return match.group(0)

        src_rel = src_match.group(2).lstrip("/")
        src_abs = os.path.join(content_path, src_rel)
        if not os.path.isfile(src_abs):
            logger.warning("thumbnails: source image not found: %s", src_abs)
            return match.group(0)

        thumb_rel = _thumb_rel_path(src_rel)
        thumb_abs = os.path.join(content_path, thumb_rel)
        centering = (0.5, 0.0) if "tn-top" in classes else (0.5, 0.5)

        if os.path.isfile(thumb_abs):
            thumb_src = f"{{static}}/{thumb_rel}"
        else:
            _pending_thumbnails[thumb_rel] = (src_abs, centering)
            thumb_src = _build_url(siteurl, thumb_rel)

        # Move title -> data-caption on <a> so image_captions skips it and lightbox uses it
        caption_attr = ""
        title_match = _TITLE_ATTR_RE.search(attrs)
        if title_match:
            caption = title_match.group(2)
            caption_attr = f' data-caption="{caption}"'
            attrs = attrs[: title_match.start()] + attrs[title_match.end() :]

        # Rewrite src to point to the thumbnail
        attrs = _SRC_STATIC_RE.sub(f'src="{thumb_src}"', attrs, count=1)

        if not re.search(r"\bwidth=", attrs, re.IGNORECASE):
            attrs = f'{attrs.strip()} width="56" height="56"'
        if not re.search(r"\bloading=", attrs, re.IGNORECASE):
            attrs = f'{attrs.strip()} loading="lazy"'

        attrs = re.sub(r"\s+", " ", attrs).strip()
        return f'<a href="{{static}}/{src_rel}"{caption_attr}><img {attrs} /></a>'

    html = _IMG_TAG_RE.sub(replace_shorthand, html)
    content_object._content = html


def _needs_regeneration(src_abs: str, dst_abs: str, target_size: tuple[int, int]) -> bool:
    if not os.path.isfile(dst_abs):
        return True
    if os.path.getmtime(dst_abs) < os.path.getmtime(src_abs):
        return True
    try:
        with Image.open(dst_abs) as existing:
            return existing.size != target_size
    except OSError:
        return True


def _create_square_thumbnail(
    src_abs: str,
    dst_abs: str,
    size: tuple[int, int],
    centering: tuple[float, float],
    quality: int,
) -> None:
    os.makedirs(os.path.dirname(dst_abs), exist_ok=True)
    ext = os.path.splitext(dst_abs)[1].lower()

    with Image.open(src_abs) as raw_img:
        img = ImageOps.exif_transpose(raw_img)
        thumb = ImageOps.fit(
            img,
            size,
            method=Image.Resampling.LANCZOS,
            centering=centering,
        )

        save_kwargs: dict[str, Any] = {"optimize": True}
        if ext in (".jpg", ".jpeg"):
            if thumb.mode not in ("RGB", "L"):
                thumb = thumb.convert("RGB")
            save_kwargs["quality"] = quality
        elif ext == ".webp":
            save_kwargs["quality"] = quality

        thumb.save(dst_abs, **save_kwargs)


def generate_thumbnails(pelican_obj: Any) -> None:
    if not _pending_thumbnails:
        return

    settings = pelican_obj.settings
    size = tuple(settings.get("THUMBNAIL_SIZE", DEFAULT_THUMBNAIL_SIZE))
    quality = int(settings.get("THUMBNAIL_QUALITY", DEFAULT_THUMBNAIL_QUALITY))
    output_path = pelican_obj.output_path

    generated = 0
    for thumb_rel, (src_abs, centering) in _pending_thumbnails.items():
        dst_abs = os.path.join(output_path, thumb_rel)
        if not _needs_regeneration(src_abs, dst_abs, size):
            continue
        try:
            _create_square_thumbnail(src_abs, dst_abs, size, centering, quality)
            generated += 1
        except Exception as exc:  # pragma: no cover
            logger.error("thumbnails: failed to generate %s from %s: %s", dst_abs, src_abs, exc)

    if generated:
        logger.info("thumbnails: generated %d thumbnail(s)", generated)

    _pending_thumbnails.clear()


def register() -> None:
    signals.initialized.connect(_reset_queue)
    signals.content_object_init.connect(process_thumbnails)
    signals.finalized.connect(generate_thumbnails)
