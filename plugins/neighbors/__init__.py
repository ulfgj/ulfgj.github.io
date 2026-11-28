"""
Pelican plugin that sets prev_article (chronologically earlier)
and next_article (chronologically later) on each article.
"""
from pelican import signals


def set_neighbors(generator):
    articles = generator.articles  # Ordered newest-first (reversed-date)
    total = len(articles)

    for i, article in enumerate(articles):
        # articles[0] is the newest post, articles[-1] is the oldest post
        # Chronologically next (later date): index i - 1 (if i > 0)
        # Chronologically prev (earlier date): index i + 1 (if i < total - 1)
        article.next_article = articles[i - 1] if i > 0 else None
        article.prev_article = articles[i + 1] if i < total - 1 else None


def register():
    signals.article_generator_finalized.connect(set_neighbors)
