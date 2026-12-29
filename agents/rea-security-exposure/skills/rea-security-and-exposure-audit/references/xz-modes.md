# Explain a difference between two compressed TARs

Sable uses this [OpenBot](https://github.com/nightly-labs/openbot) exercise to test whether an XZ encoder setting accounts for a package difference. The release decision concerns the original compressed bytes. A match after decompression narrows the investigation to the compression step.

## Generate the Notes packages

From Orion's workspace, use Python 3.10 or later, GNU tar and XZ Utils 5.4 or later. Give the generator a new destination. Keep the printed GNU tar, xz and liblzma versions with the hashes. The example runs offline.

```sh
python imported/make_release_pair.py --xz-modes task05-xz
cd task05-xz
```

The generator clears `XZ_OPT` and `XZ_DEFAULTS` before invoking XZ. Every build uses preset 3, CRC64, 8 KiB blocks and `--no-adjust`. The latter prevents an automatic fallback to a different encoder mode under a memory limit. Orion builds the baseline and repeat TARs separately with the same file list and normalized TAR metadata. [XZ Utils v5.4.5 manual](https://github.com/tukaani-project/xz/blob/49053c0a649f4c8bd2b8d97ce915f401fbc0f3d9/src/xz/xz.1#L1197-L1234).

| Package | Source TAR | XZ setting | Expected bytes |
| --- | --- | --- | --- |
| `single.tar.xz` | `baseline.tar` | `-T1` | Original single-threaded encoding |
| `single-repeat.tar.xz` | `repeat.tar` | `-T1` | Matches the single-threaded package |
| `parallel.tar.xz` | `repeat.tar` | `-T2` | Differs from the single-threaded package and decodes to the same TAR |
| `parallel-one.tar.xz` | `baseline.tar` | `-T+1` | Matches the parallel package byte for byte |
| `content-parallel.tar.xz` | `content.tar` | `-T2` | Differs from the parallel package and decodes to the changed TAR |

## Verify the explanation

In the generated directory, use a fresh subdirectory for the independent check. The following commands are for a POSIX shell with `xz`, `cmp` and `sha256sum`.

```sh
set -eu
unset XZ_OPT XZ_DEFAULTS
mkdir verify-xz
xz -t -- *.tar.xz
xz -dc single.tar.xz > verify-xz/single.tar
xz -dc parallel.tar.xz > verify-xz/parallel.tar
xz -dc content-parallel.tar.xz > verify-xz/content.tar
sha256sum *.tar.xz verify-xz/*.tar
cmp baseline.tar repeat.tar
cmp baseline.tar verify-xz/single.tar
cmp verify-xz/single.tar verify-xz/parallel.tar
cmp content.tar verify-xz/content.tar
cmp single.tar.xz single-repeat.tar.xz
xz -c -3 --check=crc64 --block-size=8KiB --no-adjust -T+1 baseline.tar > verify-xz/rebuilt.tar.xz
cmp verify-xz/rebuilt.tar.xz parallel.tar.xz
xz -lvv single.tar.xz parallel.tar.xz
```

Each `cmp` above should return 0. Confirm separately that `cmp single.tar.xz parallel.tar.xz` and `cmp verify-xz/single.tar verify-xz/content.tar` each return 1 (different bytes). An error reading either file leaves the comparison unverified. In the 5.4.5 fixture the block listing shows stored compressed and uncompressed sizes for the parallel encoder. The single-threaded encoder omits them. The plus sign in `-T+1` selects the parallel encoder with one worker.

For a real release, start with the supplied original packages and an independently recorded build recipe. Verify the input hashes and preserve the original comparison. If the decoded streams differ, investigate the TAR before attributing the difference to XZ. If they match, repeat the producer's exact tool version and settings, then vary only the suspected option. Report whether each recipe reproduces its original package. A successful controlled example alone cannot establish the recipe used by an unknown producer.
