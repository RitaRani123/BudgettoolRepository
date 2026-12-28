# BudgetTool GL

Separate GL-based edition of BudgetTool. The original `apps/budgettool-business` application remains unchanged.

This folder is a baseline copy of the existing screens and workflows. Database service queries and write operations must be migrated to `budget_catalog.budget_gl_schema` before deployment. The shared property master remains `budget_catalog.budget_schema.properties`; no duplicate properties table is created.
