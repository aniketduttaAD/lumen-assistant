# Property Setter

Loaded by Lumen load_skill before a Property Setter write. Label/default/reqd/hidden via Property Setter, not a duplicate Custom Field. add_custom_field.md does not give this workflow. User instruction: Implement the plan as specified.

Use this to change a standard field's label, default, required flag, or hidden flag. Do not add a second Custom Field for that.

1. Confirm the DocType and fieldname with get_doctype_info or a field search.
2. Create one Property Setter per property: doc_type, field_name, property, value, property_type.
   - label → Data
   - default → Text or the field's type
   - reqd → Check, value 1 or 0
   - hidden → Check, value 1 or 0
3. Search existing Property Setters for the same doc_type, field_name and property. Update that row instead of creating another.
4. Follow setup-change-protocol for the plan and confirmation.
