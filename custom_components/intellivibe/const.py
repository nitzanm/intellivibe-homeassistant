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

# Writes take a few seconds to propagate before a read reflects them, and the
# cloud is eventually consistent: a read can still return the pre-write value
# well past the usual ~3-5s (observed >6s intermittently). After a command we
# show the commanded value optimistically, then reconcile with a real poll.
WRITE_SETTLE_SECONDS: Final = 8
# If the first reconcile read still disagrees with the commanded on/off state,
# it's almost certainly lag, not a real change — poll again this often until a
# read confirms the command (so a stale read never emits a phantom flip that a
# two-way sync automation would amplify into an opposite command).
RECONCILE_RETRY_SECONDS: Final = 5
# Hard cap on how long an optimistic value may stick, so a genuinely failed or
# never-confirmed write can't leave the UI permanently wrong. Must comfortably
# exceed the worst-case read lag so normal propagation always confirms first.
OPTIMISTIC_TIMEOUT_SECONDS: Final = 30
