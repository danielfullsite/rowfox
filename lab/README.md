# Synthetic fault lab

Run from the checkout: `PYTHONPATH=. python lab/run.py` on POSIX, or `python -m lab.run` on any platform. The lab generates 5,000 invented rows, tests explicitly defined mutations and deletes its temporary data. No model or network. Results in results.json were produced by the engine, not written manually.

Important cases: a deleted row offset by money added to another; two cells swapping values; and wrong group totals that cancel in the aggregate. Clean and reordered inputs are controls, as are malformed inputs. This is not a benchmark of all possible AI errors, nor a production accuracy claim.
