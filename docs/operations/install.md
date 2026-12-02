# Installing SparkRing

The full SparkRing host installation, cabling, and cluster setup guide lives in
the core [`FujitsuPolycom/sparkring`](https://github.com/FujitsuPolycom/sparkring/blob/main/docs/operations/install.md)
repository.

## Requirements

Hardware cabling requirements (direct pair, line/path, and ring topologies over
ConnectX-7 on NVIDIA DGX Sparks) are documented in
[`docs/operations/install.md#requirements`](https://github.com/FujitsuPolycom/sparkring/blob/main/docs/operations/install.md#requirements)
in `FujitsuPolycom/sparkring`.

To install a profile from this recipe repository offline, pass `--recipes-dir`:

```bash
sudo sparkring install --recipes-dir /path/to/sparkring-recipes --profile glm53-flash-tp4
```

Or install the companion `sparkring-recipes_*_all.deb` package, which places
verified recipes at `/usr/share/sparkring/recipes/`.
