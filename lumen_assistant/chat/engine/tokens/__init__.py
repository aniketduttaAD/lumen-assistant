"""The central token system: every hosted-model call is routed, budgeted, metered and recorded here.

- ``policy``    all limits, tiers and model settings
- ``estimate``  one token estimator, calibrated from recorded usage
- ``route``     tier and model for a turn, with a reason code
- ``assemble``  the request, built within the tier budget, deterministically
- ``meter``     reserve, settle, record, ceilings
- ``gateway``   the only entry to a model: retries, one fallback, deadline, finish reason

See docs/token-system.md.
"""
