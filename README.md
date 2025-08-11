## datarefinery

Minimal pipeline to collect, parse, normalize, tag, spec, pair, and pack records.

### Quickstart

```
make install
make lint
make test
make all
```

### CLI

```
datarefinery collect examples/input
datarefinery parse examples/collected.jsonl
datarefinery normalize examples/parsed.jsonl
datarefinery tag examples/normalized.jsonl
datarefinery spec examples/tagged.jsonl
datarefinery pairs examples/spec.jsonl
datarefinery pack examples/pairs.jsonl
```

### Pipeline graph

```
input/*.txt -> collected.jsonl -> parsed.jsonl -> normalized.jsonl -> tagged.jsonl -> spec.jsonl -> pairs.jsonl -> dataset.jsonl
```


