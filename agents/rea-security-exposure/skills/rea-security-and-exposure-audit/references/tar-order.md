# Reproduce a TAR built from an explicit file list

Sable uses this [OpenBot](https://github.com/nightly-labs/openbot) exercise to explain why archives with identical files can have different SHA-256 digests. GNU tar's `--sort=name` sorts directory entries during traversal. A recipe that passes regular-file names through `--files-from` controls their order itself. [GNU tar manual](https://www.gnu.org/software/tar/manual/html_section/Reproducibility.html).

## Build the Notes examples

Use Python 3.10 or later and GNU tar (tested with 1.35 on Linux). The generator looks for `gtar` and then `tar`. From Orion's imported workspace, run the following command with a fresh destination.

```sh
python make_release_pair.py --tar-order task05-tar
```

Record the printed tool version and digests. The directory contains five uncompressed USTAR archives and the three NUL-delimited input lists. All five builds fix the timestamp, owner, group, permissions and format. The generator passes the explicit lists to GNU tar with `--no-recursion --null --files-from`. Spaces in `notes/zeta note.txt` are part of its name.

| Archive | File list | Expected result compared with baseline |
| --- | --- | --- |
| `baseline.tar` | `baseline.list0` | Stores `notes/alpha.txt` first and `notes/zeta note.txt` second. |
| `repeat.tar` | `baseline.list0` | Independent write produces identical bytes. |
| `reversed.tar` | `reversed.list0` | Both files retain their contents. Their records trade places, changing the archive digest. |
| `sorted.tar` | `sorted.list0` | Sorting the reversed list by filename bytes restores the entire baseline archive. |
| `content.tar` | `baseline.list0` | The first file changes from `alpha` to `omega` with its newline and size preserved. |

## Verify the cause

Give Themis the original archives and the lists. From inside `task05-tar`, run this independent read on those fixtures. The positions are specific to these two short regular files in USTAR. Each has a 512-byte header followed by one 512-byte block containing its data and padding.

```python
from hashlib import sha256
from pathlib import Path
import tarfile

for path in sorted(Path(".").glob("*.tar")):
    print(path.name, sha256(path.read_bytes()).hexdigest())
    with tarfile.open(path, "r:") as archive:
        for member in archive:
            with archive.extractfile(member) as stream:
                print(member.offset, member.name, sha256(stream.read()).hexdigest())

baseline = Path("baseline.tar").read_bytes()
reverse = Path("reversed.tar").read_bytes()
print("Reversal changed bytes:", baseline != reverse)
print("Reordering accounts for every byte:",
      baseline == reverse[1024:2048] + reverse[:1024] + reverse[2048:])
print("Sorting restored the baseline:", baseline == Path("sorted.tar").read_bytes())
```

All three checks should print `True`. The two records start at offsets 0 and 1024. The raw comparison includes both headers and all trailing bytes. Use the member hashes to locate the changed file in the content control. For another build pair, obtain its actual file list and layout before assigning a cause. If any bytes remain unexplained, keep that part of the review open.
