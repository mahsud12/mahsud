def log_activity(action, details="", conn=None, session=None, entity_type=None, entity_id=None):
    """Delegate to the single audit writer in add.py."""
    from add import log_activity as write_activity
    return write_activity(action, details, conn=conn, entity_type=entity_type, entity_id=entity_id)
