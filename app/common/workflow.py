STATUS_FLOW = {
    "open": ("in_progress",),
    "in_progress": ("review",),
    "review": ("closed", "in_progress", "open"),
    "closed": ("open",),
}
