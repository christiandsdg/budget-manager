# Design

## Cleaning decision

When two or more rows in a file have the same id, the analysis excludes all of them. Each one is listed as invalid, with the reason. The alternative was to keep the first row and drop the others. But a duplicate ID is ambiguous. We don't know if the first row is the mistake or the second. The project brief asks to not silently resolve ambiguous values, so we list the values as invalid. The cost is that the correct copy is also excluded, and the totals are lower than they should be until the file is fixed. 

## Architectural choice

Every transaction goes through build_transaction in validation.py. It's the only code that decides whether a transaction is valid, whether it's typed, given to add, read by the Practice 1 loader, or analyzed with pandas. For Practice 2, the alternative was to write the checks in pandas. But then there would be two copies of every rule, which is more difficult to maintain. So, validation.py remains the one set of rules for the program while pandas does the data work. 