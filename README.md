# jsample-cli

`jsample-cli` samples JSONL records with a fixed seed and prints the label balance for the sampled rows. It is built for small dataset checks where reproducible output matters more than speed.

## Quick start

```sh
python -m jsample data.jsonl --n 500 --seed 42 --out sample.jsonl
```

The command reads `data.jsonl`, keeps up to 500 records, and writes them to `sample.jsonl`.

## Options

| Flag | Default | Purpose |
| --- | --- | --- |
| `input` | required | JSONL file to read |
| `--n` | `100` | maximum records to sample |
| `--seed` | `0` | seed for the reservoir sampler |
| `--label-field` | `status` | field used for the balance report |
| `--out` | `sample.jsonl` | sampled output path |
| `--test-fraction` | `0.0` | fraction of sampled rows sent to the test split |
| `--split-dir` | `split` | directory for `train.jsonl` and `test.jsonl` |
| `--quiet` | off | suppress the balance report |

## Example input

```json
{"status":"200","path":"/index.html","bytes":1043}
{"status":"404","path":"/missing.png","bytes":0}
```

## Example report

```text
sampled 500 records -> sample.jsonl
status    count  share
   200      412  82.4%
   404       88  17.6%
```

## Splitting

Pass `--test-fraction` to write a deterministic train/test pair instead of one output file:

```sh
python -m jsample data.jsonl --n 500 --seed 42 --test-fraction 0.2 --split-dir split
```

The split uses the same seed, so rerunning the command produces the same files. A blank line in the input is ignored; a line that is not a JSON object stops the run with an error.

## Tests

```sh
python -m unittest discover -s tests
```
