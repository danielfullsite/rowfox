# The AI Spreadsheet Olympics · Event 01

[Play five rounds](https://danielfullsite.github.io/rowfox/olympics/) · [Raw answers and checks](results.json) · [Source and data license](../../lab/data/README.md)

Can a small local model tell whether four daily highs survived a CSV export? Two models tied by giving opposite answers to **every single case**.

| Instruct model | GGUF | Correct | Valid accepted | Errors caught |
|---|---|---:|---:|---:|
| Qwen2.5 1.5B | Q4_K_M | 15/24 | 4/12 | 11/12 |
| Qwen2.5 0.5B | Q4_K_M | 12/24 | 12/12 | 0/12 |
| SmolLM2 360M | Q8_0 | 12/24 | 0/12 | 12/12 |

The 1.5B model missed case 2, a swap. It also rejected eight valid exports. A constant answer gets half the points. Equal scores share a rank. No invalid answers occurred. This is a fixed, public, small test of one prompt and these specific quantizations. It cannot establish broader model superiority or predict full workbook performance. The models judged supplied pairs. They did not generate the corruptions.

## Protocol

On 2027-01-01 we used 96 historical observations from Seattle, four consecutive records starting every 60 rows. Seed 29 controls assignment and order. The 12 corrupted exports have four each of swapped temperatures, +0.1°C edits and omissions. The 12 controls keep all pairs. Export order is shuffled and can coincide with the source. Compare by date. Python compares sorted rows independently, which suffices because this generator preserves numeric formatting. Rowfox 0.7.6 independently checked all 24 with date as key and temp_max numeric. It agreed on every case and is excluded from the model ranking.

Python 3.12.16, llama-cpp-python 0.3.38 CPU, Intel Xeon Platinum 8573C, 4 threads, explicit ChatML, context 512, seed 29, temperature 0, maximum 8 output tokens. One separate chat per pair, no tools, no examples, no retries. See [run.py](run.py) for exact messages. Strip whitespace and uppercase the reply. Only PASS or FAIL earns credit if correct. Results may vary across builds or hardware. No hosted model calls. The game aligns dates for people and compares their five answers to stored verdicts on the same five pairs. Humans and models see different layouts. The clock is only for people.

## Reproduce from the repository root

Use Python 3.12. Offline score verification requires only the standard library.

~~~sh
python docs/olympics/score.py
python -m pip install rowfox==0.7.6 llama-cpp-python==0.3.38
python docs/olympics/run.py --output checks.json
~~~

Download one Instruct GGUF from the pinned URL in the relevant models entry of results.json. Check its SHA-256 against that entry before loading it. Use a trusted release. Then run

~~~sh
python docs/olympics/run.py model.gguf --output mine.json
python docs/olympics/score.py mine.json
python -m http.server 8080 --bind 127.0.0.1 --directory docs
~~~

Open http://127.0.0.1:8080/olympics/ to play. No account, tracking scripts or score uploads. The share button uses your device share sheet or clipboard.

## Enter another model

Open a [Rowfox issue](https://github.com/danielfullsite/rowfox/issues/new) with the public model URL and revision, quantization, environment, runner version and all 24 raw answers from mine.json. Use the unchanged protocol on public data. Do not include tokens, private files or weights. Submissions need independent reproduction before inclusion. Tool-assisted runs and other prompts belong in separate experiments.

Independent Rowfox project. No affiliation with the IOC or model providers.

## Manual event

[Run the one-message test](https://danielfullsite.github.io/rowfox/olympics/manual.html) · [Batch 01 prompt](batch.txt)

This event uses a single conversation. It does not compete with the 24 separate local calls. Use a fresh chat with no tools, prior context or memory. Submit the original prompt exactly once. Report the date, displayed model and mode, and a provider-hosted public transcript of this dedicated run. Never share private chats. Keep the first reply. Record nonconforming replies as format failures without a numerical rank. Scored replies must contain lines 01 through 24 in order, one space and uppercase PASS or FAIL, with outer whitespace trimmed. Each match earns one point. Rank verified runs by total with tied ranks. Keep versions separate. The local evidence download cannot verify identity. Reviewers must compare the transcript, fixed prompt and recomputed counts before publication. Shared answers and public prompts can bias the results.
