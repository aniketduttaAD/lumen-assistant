# Creating a User

Loaded by Lumen load_skill before a User create. Never set a password; welcome email; duplicate email halt; roles as child rows. No existing skill covers User create. User instruction: Implement the plan as specified.

Never set a password. Leave the password empty and send the welcome email so the person sets their own.

1. Search User by email. If that email already exists, stop and show the existing user. Do not create a duplicate.
2. Required: email, first name. User type is System User unless they asked for a website login.
3. Roles go on the roles child table as rows `{ "role": "Sales User" }`, not as a comma-separated string.
4. After save, say the welcome email was requested. Do not read back any secret.
