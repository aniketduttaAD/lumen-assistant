# Financial Reports

Loaded by Lumen load_skill before P&L, Balance Sheet, Cash Flow, Trial Balance, GL, Gross Profit, AR, AP answers. Those must come from generate_report, never summed invoices. generate_report.md is a tool usage skill, not this playbook. User instruction: Implement the plan as specified.

These answers must come from generate_report. Never add up Sales Invoice or GL Entry rows yourself.

1. report_list with the user's words.
2. report_requirements for the report name.
3. generate_report with company and the date range. Ask for the company and dates if missing.
4. Quote the report totals. A chart may follow, using those totals only.
