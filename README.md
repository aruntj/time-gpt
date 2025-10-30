# Setup
UV is the package manger for this project and as such should be installed to run this project

## Start by installing uv
[Read the docs](https://docs.astral.sh/uv/getting-started/installation/)


```console
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Run setup 
The setup script ingests tsdb blocks in `data` folder and brings up prometheus container.

```console
uv run python -m scripts.setup
```

# Execute script
```cursor
uv run python -m main
```


# Data ingest
TSDB blocks to be ingested into prometheus are located under the `data` directory. Add a directory eg `cognizant` which contains tsdb blocks for ingest and run the setup script.