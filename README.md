# Photo Merger

Merges photos in pairs for efficient half-size printing on 4x6 prints.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python merge_photos.py /path/to/photo/directory
```

## Output

- Merged photos saved to `merged_output/` folder
- `merge_manifest.json` listing all merged pairs and processing details
- All merged images downsampled to max 3648×5472 resolution with 4:6 aspect ratio

