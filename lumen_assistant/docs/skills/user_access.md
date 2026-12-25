# User Access

Loaded by Lumen load_skill before changing User roles. Roles child table is replaced, not merged; refuse locking out the last System Manager. No existing skill covers this. User instruction: Implement the plan as specified.

The roles child table is replaced, not merged. Read the current roles first, then write the full list the user asked for.

1. Never remove System Manager from the last System Manager. Count enabled System Managers before that change. If this would leave none, refuse.
2. User Permission rows need user, allow (the DocType), and for_value.
3. Do not enable a user as Administrator.
4. Confirm the change in business words: which person, which access.
