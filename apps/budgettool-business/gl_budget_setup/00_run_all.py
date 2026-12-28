# Databricks notebook source
# MAGIC %md
# MAGIC # Run GL Budget setup notebooks
# MAGIC Import the other notebooks into one Workspace folder, then update this path.
# COMMAND ----------
notebook_folder = "/Workspace/Users/your.email@company.com/BudgetTool_GL_Setup"
# COMMAND ----------
dbutils.notebook.run(f"{notebook_folder}/01_create_tables", 0)
dbutils.notebook.run(f"{notebook_folder}/02_seed_dummy_data", 0)
dbutils.notebook.run(f"{notebook_folder}/03_validate_relationships", 0)
print("All setup notebooks completed.")
