#!/usr/bin/env python3
"""
Migrate 2004-2008 website backup diary entries into Pelican blog posts.
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import sys
from typing import List, Optional, Tuple
from bs4 import BeautifulSoup


SKIP_FILES = {
    'diary2006-12-info.html',
    'backup_2006-oct.html',
    'www.kcturnov.html',
}


def clean_title(title_raw: str) -> str:
    """Clean and capitalize a raw title string."""
    t = title_raw.replace('_', ' ').strip()
    t = re.sub(r'\s+', ' ', t)
    return t[0].upper() + t[1:] if t else ''


def get_smart_title(lines: List[str], subject: Optional[str], post_date: str) -> str:
    """Determine a human-readable title from subject tag or opening text."""
    if subject:
        return clean_title(subject)

    # Filter out non-content lines
    content_lines: List[str] = []
    for l in lines:
        clean = l.strip()
        if not clean:
            continue
        if clean.startswith('__IMG_MARKER') or clean.startswith('link_of_the_day') or clean.startswith('links_of_the_day'):
            continue
        if re.match(r'^\[\d{1,2}:\d{2}\]$', clean):
            continue
        content_lines.append(clean)

    if not content_lines:
        return f'Diary entry {post_date}'

    first = content_lines[0]
    # Strip leading ellipses/punctuation
    first = re.sub(r'^[.\s,;:-]+', '', first).strip()

    # Check for short exclamation or opening greeting
    first_clean = re.sub(r'[\.\!\?]+$', '', first).strip().lower()
    if first_clean in ['yes', 'yeah', 'hi', 'hi diary', 'hej', 'hej mamma', 'whoa', 'ok', 'great', 'oh'] and len(content_lines) > 1:
        second = re.sub(r'^[.\s,;:-]+', '', content_lines[1]).strip()
        first = f'{first.rstrip(".!?")} - {second}'
    elif first_clean.startswith('oh ') or first_clean.startswith('oh...'):
        first = re.sub(r'^oh[\s.]+', '', first, flags=re.IGNORECASE).strip()

    # Replace ellipsis with comma/space for sentence splitting so 'foo... bar' doesn't cut prematurely
    normalized = re.sub(r'\.{2,}', ' - ', first)
    sentences = re.split(r'[\.\!\?]', normalized)
    sentence = sentences[0].strip()
    if len(sentence) < 15 and len(sentences) > 1 and sentences[1].strip():
        sentence = f'{sentence}: {sentences[1].strip()}'

    # If too long, truncate cleanly at word boundary
    if len(sentence) > 65:
        sentence = sentence[:65].rsplit(' ', 1)[0]

    # Clean trailing hanging words like "and", "with", "at", "the", "in", "to", "for"
    while True:
        cleaned = re.sub(r'\s+(and|with|at|the|in|to|for|of|or|a|an)$', '', sentence, flags=re.IGNORECASE).strip()
        if cleaned == sentence:
            break
        sentence = cleaned

    if not sentence:
        sentence = f'Diary entry {post_date}'

    return clean_title(sentence)


def parse_post(html_path: str, seen_slugs: Optional[set] = None) -> Optional[Tuple[str, str, str]]:
    """
    Parse a diary HTML file and return (filename, markdown_content, title).
    """
    fname = os.path.basename(html_path)
    if 'topnumbers' in fname or fname in SKIP_FILES:
        return None

    m = re.search(r'diary(\d{4}-\d{2}-\d{2})', fname)
    if not m:
        return None
    post_date = m.group(1)

    raw_bytes = None
    with open(html_path, 'rb') as f:
        raw_bytes = f.read()

    # Decode with windows-1250 / fallback
    soup = None
    for enc in ['windows-1250', 'iso-8859-2', 'utf-8', 'cp1252']:
        try:
            soup = BeautifulSoup(raw_bytes, 'html.parser', from_encoding=enc)
            break
        except Exception:
            pass

    if not soup:
        return None

    td = soup.find('td')
    if not td:
        return None

    # Check for explicit subject
    subj_tag = soup.find(class_='subject')
    subject = None
    if subj_tag:
        subject = subj_tag.get_text().strip()
        subj_tag.decompose()

    # Check for time stamp e.g. [22:20]
    time_str = '12:00:00'
    text_content = td.get_text()
    time_m = re.search(r'\[(\d{1,2}:\d{2})\]', text_content)
    if time_m:
        raw_time = time_m.group(1)
        if len(raw_time) == 4:
            raw_time = '0' + raw_time
        time_str = f'{raw_time}:00'

    # Remove headers, scripts, styles, hr, i
    for tag in td.find_all(['hr', 'i', 'script', 'style']):
        tag.decompose()

    # Process images inside anchors: <a href="...*.jpg"><img src="...*tn.jpg"></a>
    images_md: List[str] = []
    for a in td.find_all('a'):
        img = a.find('img')
        href = a.get('href', '')
        if img and href:
            img_src = img.get('src', '')
            if 'webimg.webzdarma' in img_src or 'wz.cz' in img_src:
                a.decompose()
                continue
            full_fname = os.path.basename(href)
            tn_fname = os.path.basename(img_src)
            alt = img.get('alt') or full_fname
            md_img = f'[![{alt}]({{static}}/images/albums/{tn_fname})]({{static}}/images/albums/{full_fname})'
            a.replace_with(f'__IMG_MARKER_{len(images_md)}__')
            images_md.append(md_img)

    # Process standalone images
    for img in td.find_all('img'):
        img_src = img.get('src', '')
        if 'webimg.webzdarma' in img_src or 'wz.cz' in img_src:
            img.decompose()
            continue
        fname_img = os.path.basename(img_src)
        alt = img.get('alt') or fname_img
        md_img = f'![{alt}]({{static}}/images/albums/{fname_img})'
        img.replace_with(f'__IMG_MARKER_{len(images_md)}__')
        images_md.append(md_img)

    # Process links
    for a in td.find_all('a'):
        href = a.get('href', '')
        text = a.get_text().strip()
        if href and text:
            a.replace_with(f'[{text}]({href})')

    # Convert line breaks
    for br in td.find_all('br'):
        br.replace_with('\n')

    raw_lines = [l.strip() for l in td.get_text().splitlines()]
    while raw_lines and not raw_lines[0]:
        raw_lines.pop(0)
    while raw_lines and not raw_lines[-1]:
        raw_lines.pop()

    title = get_smart_title(raw_lines, subject, post_date)
    slug = re.sub(r'[^a-zA-Z0-9\s-]', '', title).strip().lower()
    slug = re.sub(r'[\s]+', '-', slug)
    if not slug:
        slug = f'diary-{post_date}'

    # Disambiguate duplicate slugs
    if seen_slugs is not None:
        if slug in seen_slugs:
            slug = f'{slug}-{post_date}'
        seen_slugs.add(slug)

    body_text = '\n'.join(raw_lines)
    for idx, md_img in enumerate(images_md):
        body_text = body_text.replace(f'__IMG_MARKER_{idx}__', f'\n\n{md_img}\n\n')

    # Normalize double linebreaks
    body_text = re.sub(r'\n{3,}', '\n\n', body_text).strip()

    # Allow consecutive image thumbnails to sit inline side-by-side
    img_pattern = r'((?:\[!\[.*?\]\(.*?\)\]\(.*?\)|!\[.*?\]\(.*?\)))\n\n+(?=(?:\[!\[.*?\]\(.*?\)\]\(.*?\)|!\[.*?\]\(.*?\)))'
    while True:
        body_text, n_repl = re.subn(img_pattern, r'\1 ', body_text)
        if n_repl == 0:
            break

    # Replace multiple leading blockquotes (e.g. >> or >>>) with a single >
    body_text = re.sub(r'(?m)^>{2,}\s*', '> ', body_text)
    # Also handle inline ">> [link]" occurrences
    body_text = re.sub(r'>>\s*(\[.*?\]\(.*?\))', r'> \1', body_text)

    year = post_date.split('-')[0]
    out_filename = f'{post_date}-{slug}.md'

    md_content = f"""Title: {title}
Date: {post_date} {time_str}
Slug: {slug}
Category: blog
Tags: diary, archive, {year}

{body_text}
"""
    return out_filename, md_content, title


def migrate(source_dir: str, posts_dir: str, dry_run: bool = False) -> int:
    """Migrate all diary files from source_dir to posts_dir."""
    pattern = os.path.join(source_dir, '*', '*.html')
    files = sorted(glob.glob(pattern))

    count = 0
    os.makedirs(posts_dir, exist_ok=True)
    seen_slugs: set[str] = set()

    # Prepopulate with existing posts' slugs (excluding 2004-2008)
    for existing_md in glob.glob(os.path.join(posts_dir, '*.md')):
        fname = os.path.basename(existing_md)
        if fname.startswith(('2004-', '2005-', '2006-', '2007-', '2008-')):
            continue
        with open(existing_md, 'r', encoding='utf-8') as f:
            for line in f:
                if line.startswith('Slug:'):
                    seen_slugs.add(line.split(':', 1)[1].strip())
                    break

    for fpath in files:
        res = parse_post(fpath, seen_slugs=seen_slugs)
        if not res:
            continue
        out_fname, md_content, title = res
        out_path = os.path.join(posts_dir, out_fname)

        if dry_run:
            print(f'[DRY RUN] Would write: {out_fname} ("{title}")')
        else:
            with open(out_path, 'w', encoding='utf-8') as out_f:
                out_f.write(md_content)
            count += 1

    return count


def main() -> None:
    parser = argparse.ArgumentParser(description='Migrate 2004-2008 diaries to Pelican.')
    default_src = os.path.join(
        os.path.dirname(__file__),
        '..',
        '..',
        '..',
        '..',
        '.gemini',
        'antigravity',
        'brain',
        'd80c4e1f-c927-4903-8c51-9dcd29ec6066',
        'scratch',
        'unpacked',
        'ulf.wz.cz',
        'ulf.wz.cz',
        'diaries',
    )
    # Also fallback to absolute path if relative fails
    if not os.path.exists(default_src):
        default_src = '/Users/ulfgj/.gemini/antigravity/brain/d80c4e1f-c927-4903-8c51-9dcd29ec6066/scratch/unpacked/ulf.wz.cz/ulf.wz.cz/diaries'

    default_posts = os.path.join(os.path.dirname(__file__), '..', 'content', 'posts')

    parser.add_argument('--source', default=default_src, help='Path to diaries source directory')
    parser.add_argument('--posts-dir', default=default_posts, help='Path to content/posts directory')
    parser.add_argument('--dry-run', action='store_true', help='Preview migration without writing files')

    args = parser.parse_args()

    if not os.path.isdir(args.source):
        print(f'Error: source directory not found: {args.source}', file=sys.stderr)
        sys.exit(1)

    print(f'Starting migration from: {args.source}')
    print(f'Destination: {args.posts_dir}')
    migrated_count = migrate(args.source, args.posts_dir, dry_run=args.dry_run)
    print(f'Successfully migrated {migrated_count} diary posts.')


if __name__ == '__main__':
    main()
