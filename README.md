# aigc-label-check

Lint saved GB 45438-2025 AI-content metadata label strings and recorded carrier locations offline.

[![Checks](https://github.com/bde-labs/aigc-label-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/aigc-label-check/actions/workflows/checks.yml) ![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.11+, zero dependencies):

```sh
# Run without installing. Pass a local JSON carrier file.
uvx --from git+https://github.com/bde-labs/aigc-label-check aigc-label-check --labels path/to/labels.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/aigc-label-check
aigc-label-check --labels path/to/labels.json --first-write

# Or clone the repository and run the module on the bundled samples
git clone https://github.com/bde-labs/aigc-label-check.git && cd aigc-label-check
python3 -B -m aigc_label_check.cli --labels samples/clean_bare.json
python3 -B -m aigc_label_check --labels=samples/clean_wrapped.json --first-write
bash check
```

Example output for `samples/clean_bare.json`:

```text
carrier[0] container=png-xmp form=bare
summary status=PASS carriers=1 errors=0 warnings=0
```

## Input and exit codes

An offline linter for saved GB 45438-2025 AI-content metadata label strings and their recorded locations. Python 3.11 or later is required; no packages or network access are needed.

The input is a UTF-8 JSON array of objects, each with exactly three string keys: `container`, `location`, and `value`. The `value` is itself a JSON string containing the label object, either bare or wrapped in an `AIGC` object. An empty array is valid. The report lists carriers, findings, and a summary. Exit status is 0 for a pass, including warnings; 1 for lint errors; and 2 for invalid input or arguments. `--first-write` compares producer and propagator names and IDs.

## Supported recorded locations

This is a closed list. Location names must match exactly.

| Container | Recorded location | Guide form |
| --- | --- | --- |
| `png-xmp` | `iTXt XMP property TC260:AIGC` | bare |
| `png-text` | `tEXt keyword AIGC` | wrapped |
| `jpeg-xmp` | `APP1 XMP property TC260:AIGC` | bare |
| `jpeg-exif` | `EXIF UserComment` | wrapped |
| `mp4` | `moov.udta.meta key AIGC` | bare |
| `mkv` | `Segment.Tags.Tag.SimpleTag with TagName AIGC` | bare |
| `mp3` | `ID3v2 TXXX description AIGC` | bare |
| `flac` | `VORBIS_COMMENT key AIGC` | bare |
| `wav` | `RIFF sub-chunk id AIGC` | bare |
| `docx` | `docProps/custom.xml property AIGC` | bare |
| `pdf` | `Document Information Dictionary key /AIGC` | bare |

The guide forms and locations are implementation guidance, distinct from the mandatory standard. The PNG `tEXt` row treats `AIGC` as the keyword; the value is the label string. Audio rows reflect guide summaries and should be verified against the applicable source for a real workflow. Other formats, including HEIF, are excluded from this closed list.

This tool checks the label string and recorded location only, not the file itself. A clean result does not prove that a file is AI-generated or authentic. Labels do not survive re-encoding. This is not legal advice and says nothing about any provider.

## Prior art

Related projects include `StarPluckerZ/AigcTotal`, `feely0208/dsh-ai-label-verify`, `CochonnetY/AI-check`, `uYoaiXiL/aigc_image_metadata`, and `gtkit/aigc`. This implementation is independent and operates only on saved strings.

## Contributing

Bug reports and synthetic fixtures are welcome. Open an [issue](https://github.com/bde-labs/aigc-label-check/issues) or start a [discussion](https://github.com/bde-labs/aigc-label-check/discussions). Run `bash check` from the repository root to verify all tests offline.
