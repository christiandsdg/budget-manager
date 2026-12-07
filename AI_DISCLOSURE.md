# AI Disclosure

## Practice 2

After receiving feedback on Practice 1, I reviewed the entire codebase so that I understand how each module works and how they depend on each other.

I used Claude Opus 5.5 to plan the new release, explain pandas concepts, and write code and documentation.

Claude assisted with writing `analysis.py`. This includes the functions `load_dataset`, `overview`, `monthly_summary`, `expense_ranking`, `filter_transactions` and `export_reports`. It also includes the helpers `_read_raw` and `_totals`, the `Dataset` class and the `DataFileError` exception.

In `cli.py`, Claude assisted with writing the `analyze`, `filter` and `export` commands. The functions behind them are `run_analysis`, `show_analysis`, `show_filtered`, `show_invalid` and `show_table`.

Claude also assisted with writing the tests in `test_analysis.py` and the Release 2 tests in `test_cli.py`. It created both sample CSV files in `data/`. It wrote a draft of the README and this disclosure. 

I made the design decisions. I chose to reuse the existing validation function instead of rewriting the rules in pandas. I chose to exclude every row that shares an id. I wrote the Interpretation section of the README and DESIGN.md myself. 

Check 1. I ran analyze on data/sample_transactions.csv and added up January's EUR expenses by hand. I expected 950.00 + 62.40 + 54.60 + 88.15 + 35.00 + 48.75 = 1,238.90 and a balance of 2,400.00 − 1,238.90 = 1,161.10. The monthly summary showed exactly 1,238.90 and 1,161.10, so no correction was needed.

Check 2. data/sample_invalid.csv has two rows with the id T003. Under my duplicate policy, I expected both to be excluded. Thus leaving 3 valid rows. The Practice 1 loader gave 4 valid rows, because it kept the first T003. The updated design was set up to exclude both copies, and it now reports 3 valid rows and lists both T003 rows as duplicates. A test checks this, `test_every_row_sharing_a_duplicate_id_is_excluded`.

Explanation of monthly grouping: The monthly grouping functionality takes the date of each valid row and creates a new month column. It gives every row an income amount and an expense amount. One of them must always be zero by logic. It then groups them by currency and month and sums the income and expenses in each group. The balance is the income minus expenses. Sums are done in whole cents and then divided by 100 to prevent rounding errors. 

Explanation of category percentages: The category percentage functionality uses expense rows only, ignoring income. It sums the expenses per currency and per category. The percentage is the category expense divided by the total for that currency, rounded to two decimals. If a currency's total is zero, the share appears as N/A instead of returning a dividing-by-zero error. The results are sorted in descending order within each currency. 

Explanation of invalid row handling: For the invalid row handling functionality, the CSV is read with every cell as text, so pandas doesn't change values before checking. It stops with a clear error for a missing file, an empty one, no rows, or missing or misspelled columns. Every row is sent through `build transaction`, the same validation gate as before. A failing row gets to the invalid list with its row number and all its reasons. For a row whose ID appears more than once: all copies are excluded because they're ambiguous, and you can't know which one is right. Only the valid rows are then analyzed. The original file is only read and never changed. 



## Practice 1

I acknowledge the use of [Claude (Anthropic), model Claude Opus 5.5](https://claude.ai) to explain Python concepts and to generate most of the implementation of this budget manager: all five modules in `src/budget_manager/` (`models.py`, `validation.py`, `services.py`, `storage.py`, `cli.py`), the fixes to `pyproject.toml`, and a draft of this disclosure. Claude worked directly in my project folder, tested the code, and committed each change. Every AI-made commit carries a `Co-Authored-By: Claude` line, so its contributions can be seen in `git log`.

The prompts used include:

- "When you create a class, how do you specify the data types?" and "Why are you using frozenset?"
- "Help me create the repo and I'll have you do it."
- "Do not add the `__init__.py` because it's not in the requested architecture."
- Answers to Claude's design questions: reject unknown categories, accept any valid ISO currency, store amounts as `Decimal` with at most 2 decimal places, generate IDs automatically (T001, T002, …)
- "Just remember the scope from the slides. Do only what's necessary, while implementing validation."
- "Give me the error before I reach the end of creating the transaction."
- "The report menu looks strange. Make it look better."
- "Help me push to git."
- "Write the AI disclosure for me."

The output of these prompts was used to build Release 1 of the application. I set up the project with uv, decided the business rules and the scope listed above, asked for changes where the result didn't match what I wanted (removing filtering as out of scope, checking each field as it is typed, a clearer report layout), and agreed to the policy of refusing a data file with invalid rows rather than partly loading it. I ran the application on my machine (add, list, report, restart and reload) and tried invalid inputs to confirm they are rejected with clear messages. The generated code is kept as Claude wrote it, apart from the changes I requested.
