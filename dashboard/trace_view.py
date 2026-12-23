"""Helpers for preparing trace rows for the dashboard table and CSV export."""


def filter_trace_rows(rows, search_text: str):
    """Filter trace fields with a case-insensitive literal substring search."""
    needle = search_text.strip()
    if not needle:
        return rows

    searchable = (
        rows[["agent_name", "step_name", "run_id", "error"]]
        .fillna("")
        .astype(str)
        .agg(" ".join, axis=1)
    )
    return rows[searchable.str.contains(needle, case=False, na=False, regex=False)]


def prepare_trace_views(rows, preview_limit: int = 500):
    """Return a newest-first preview and the complete newest-first export frame."""
    ordered = rows.sort_values("started_at_fmt", ascending=False)
    preview = ordered.head(max(0, preview_limit))
    return preview, ordered


def should_fallback_to_all_available(selected_window, database_trace_count, window_trace_count):
    """Return True when a non-All window is empty but the database has traces."""
    return (
        selected_window != "All available"
        and database_trace_count > 0
        and window_trace_count == 0
    )
