# Creating an ERPNext Lead

Loaded by Lumen load_skill before create_document Lead. Distinct from CRM Lead; dedupe on org/website/email; do not invent contact data. No existing skill covers ERPNext Lead create. User instruction: Implement the plan as specified.

This is ERPNext Lead, not CRM Lead. If CRM Lead is what they use, say so and stop.

1. Deduplicate on organisation name, website, and email before creating.
2. Do not invent a phone, email, or contact person. Leave those empty unless the user gave them or a fetched official page showed them.
3. company_name or lead_name is required, depending on the site's Lead form. Call get_doctype_info("Lead") first.
4. Status defaults to the site default. Do not submit anything.
