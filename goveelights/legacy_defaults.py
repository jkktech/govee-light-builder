"""Defaults that older versions used without storing them in govee_config.json.

This is the public copy: there are no earlier defaults to keep, so nothing is migrated
(see config.migrate_legacy_defaults). A value of None means "nothing to migrate".
"""

LEGACY_DEFAULTS = {
    "schedule.lat": None,
    "schedule.lon": None,
    "game.teams": None,
}
