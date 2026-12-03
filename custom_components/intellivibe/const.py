"""Constants for the Pentair IntelliVibe integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "intellivibe"

CONF_USERNAME: Final = "username"
CONF_ACCESS_TOKEN: Final = "access_token"
CONF_ID_TOKEN: Final = "id_token"
CONF_REFRESH_TOKEN: Final = "refresh_token"

# Cloud polling. Kept conservative to avoid Cognito throttling (the known
# pypentair TooManyRequestsException gotcha with aggressive polling).
UPDATE_INTERVAL: Final = timedelta(seconds=60)

# Writes take a few seconds to propagate to reads; refresh shortly after a command.
WRITE_SETTLE_SECONDS: Final = 5
