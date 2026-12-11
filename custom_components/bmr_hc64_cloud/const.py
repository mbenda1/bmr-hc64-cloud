DOMAIN = "bmr_hc64_cloud"

CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_SCAN_INTERVAL = 60
# Room names and mode names normally change rarely. Refresh them periodically,
# but do not request them on every normal poll.
CONFIG_REFRESH_INTERVAL = 6 * 60 * 60

DATA_ROOMS = "rooms"
DATA_HDO = "hdo"
DATA_MODES = "modes"
