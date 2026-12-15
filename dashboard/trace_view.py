"""Helpers for preparing trace rows for the dashboard table and CSV export."""


def prepare_trace_views(rows, preview_limit: int = 500):
    """Return a newest-first preview and the complete newest-first export frame."""
    ordered = rows.sort_values("started_at_fmt", ascending=False)
    preview = ordered.head(max(0, preview_limit))
    return preview, ordered
