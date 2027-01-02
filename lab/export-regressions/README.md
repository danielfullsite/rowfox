# Three regression checks for real export pipelines

These are independent experiments on public code and test data. They do not imply adoption, sponsorship or a problem with a released build. No third-party service or user data is needed.

Run the small controls from this directory with Python 3.12 and Rowfox 0.7.8.

```sh
uv run --python 3.12 --with rowfox==0.7.8 check.py replay
```

Or install the pinned package in a test environment and use `python check.py replay`. Replay checks eight expected outcomes on compact fixtures. It exits successfully when the differences, invalid input and passing controls are classified as expected. To check actual exports in CI, run the corresponding command below after generating the files. These commands exit 0 for equality, 1 for differences and 2 for invalid inputs. They print up to ten findings with values. Use public or synthetic fixtures.

## Corrected rankings on disk

[Base model](https://github.com/mattay/tourrankings/blob/6ac7a164e7d23f77c6a30cbc2cb12aa068eb876f/src/models/dataModel_csv.js) · [Proposed update](https://github.com/mattay/tourrankings/blob/678f17633fb109a27cff1fc269b3b750cf203adb/src/models/dataModel_csv.js)

Start each run with a new temporary CSV containing these rows.

```csv
id,rank,team
A,1,Red
B,2,Blue
C,3,Green
```

In the project's own JS test harness, with the CSV model imported and a fresh path for each variant, exercise the file writer.

```js
const model = new CSVdataModel(path, ["id"])
model.csvHeaders = ["id", "rank", "team"]
await model.update([
  {id: "A", rank: 2, team: comma ? "Red, East" : "Red"},
  {id: "B", rank: 1, team: "Blue"}
])
```

```sh
python check.py ranks plain.csv
python check.py comma with-comma.csv
```

I ran the model with csv-parser 3.2.1, a local import for the project's string helper and logging stubbed. Both file reads and writes ran. The plain variant left two stale ranks on the base revision even though the rank sum stayed at six. The proposed update passed that case. The comma variant on that update wrote four fields in a three-column file. An independently quoted control passed. A serializer that quotes values containing delimiters should cover this separate writer case.

## CSV cut versus EDL boundary

[Base exporter](https://github.com/clean09/video-sense/blob/064731ae273cfd8cf7f6f5acb6e88c2a901224db/scripts/export.py) · [Proposed update](https://github.com/clean09/video-sense/blob/33b0209806e5d3194478fcae387d6f974eb85402/scripts/export.py)

Point EXPORTER at a reviewed local copy of scripts/export.py. Use a fresh directory for each revision.

```sh
set -eu
python make_frames.py cuts
for d in cuts/*; do
  python "$EXPORTER" "$d" --format csv
  python "$EXPORTER" "$d" --format edl
done
python check.py frames cuts
```

At 3599 seconds and 23.98 fps the first EDL event ended at frame 86290 while the original CSV recorded 86304. The updated exporter passed all five rates for this cut. The adapter converts the final timecode of the first event to a frame using the whole-number non-drop timecode base. This checks agreement for this fixture only. It does not test video analysis.

## Source versus generated country data

[Snapshot](https://github.com/mledoze/countries/tree/195e79e85832b22213ccc6dac4bc330c30ca2bf9) · [Release process](https://github.com/mledoze/countries/blob/195e79e85832b22213ccc6dac4bc330c30ca2bf9/.github/workflows/release.yml)

```sh
python check.py countries /path/to/countries
```

The checked-in root JSON contained 253 IDs. Both checked-in distribution files agreed on 250. XAB, XNC and XSO appeared only in the source. The adapter compares the root JSON to the CSV by cca3 across seven fields. The replay uses a reduced illustrative dataset. The upstream project allows contributors to defer rebuilding and generates fresh files on release. I did not test a freshly generated release. The appropriate place for this check would be **after** generation, with deliberate exclusions documented if applicable.

Prepared with AI assistance by the Rowfox project. No upstream workflows were enabled.
