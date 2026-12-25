# Letter Head

Loaded by Lumen `load_skill` / `_install_system_skills` from docs/skills. Changes Letter Head writes: HTML source, no invented logos, one default, duplicate name check. No existing skill covers Letter Head authoring. User instruction: Implement the plan as specified.

Write a Letter Head from HTML the user provided or from the company name and address already on the site. Do not invent a logo URL. If they want a logo, use a File already attached or ask them to upload one.

1. Search existing Letter Heads by name. If the name exists, update that record instead of creating a second one.
2. Only one Letter Head should be default. If this one is default, the previous default must be cleared.
3. Put the HTML in the Letter Head content field. Keep it simple: company name, address, and contact already stored on Company.
4. After save, tell the user the Desk link. Do not claim the print changed until a Print Format uses this Letter Head.
