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

# Writes take a few seconds to propagate before a read reflects them (observed
# ~3-5s against a live CLW1). After a command we show the commanded value
# optimistically, then reconcile with a real poll once the device has settled.
WRITE_SETTLE_SECONDS: Final = 8
# Hard cap on how long an optimistic value may stick, so a failed/slow reconcile
# can never leave the UI permanently wrong.
OPTIMISTIC_TIMEOUT_SECONDS: Final = 25
