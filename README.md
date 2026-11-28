Full name: Sarthak Parashetti  
Email: sarthak.parashetti@mitwpu.edu.in  
Video: https://drive.google.com/file/d/1w8C4fs2G4ZroVGNu6BwOwobBBg8hFlDX/view?usp=sharing  
Run: python ridgeline_check.py <path-to-pack-folder>

# Ridgeline Network Checker

A reusable Python-based data-quality checker developed for the Aeron Systems AI Research Engineer Intern assignment.

The checker analyses weather station observations, identifies suspicious measurements, detects timestamp and GPS-related issues, and generates a structured `flags.csv` file containing recommended actions.

## Requirements

- Python 3.9 or newer
- NumPy
- Pandas

## Installation

Install the required dependencies:

```bash
python -m pip install -r requirements.txt
```

## Running the checker

Run the following command from the repository directory:

```bash
python ridgeline_check.py "<path-to-ridgeline-data-pack>"
```

The data pack should contain the following structure:

```text
ridgeline_data_pack/
│
├── stations.csv
├── maintenance_log.md
│
├── data/
│   ├── S01.csv
│   ├── S02.csv
│   └── ...
│
└── gps/
    ├── S01.nmea
    ├── S02.nmea
    └── ...
```

The checker reads the station metadata, weather observations and GPS files, then generates `flags.csv` in the current working directory.

## Generating the network health report

After generating `flags.csv`, run:

```bash
python make_report.py "<path-to-ridgeline-data-pack>"
```

This generates the network health report in HTML format.

The PDF report is provided separately as `report.pdf`.

## What the checker identifies

### 1. Timeline and clock issues
- Backward timestamp jumps.
- Duplicate timestamp groups.
- Logger clock offsets.
- GPS and logger timestamp differences.

### 2. Missing observations
- Unexpected gaps in station observations.
- Missing intervals of one hour or more.

### 3. Individual sensor problems
- Impossible or suspicious physical readings.
- Temperature sensor error codes.
- Relative humidity readings above 100%.
- Prolonged identical readings indicating possible sensor or logger freezing.

### 4. Comparisons between stations
- Unusual atmospheric pressure changes.
- Wind-speed measurement scale changes.
- Temperature differences associated with sunlight exposure.
- Rainfall inconsistencies between neighbouring stations.

### 5. Station metadata
- Differences between installation information and GPS-derived position or elevation.

## Maintenance records and assumptions

The checker does not automatically parse the maintenance notebook. Maintenance records are used during human review to corroborate possible sensor replacements, calibration issues and other station problems.

The analysis uses the following assumptions:

- Timestamps represent interval-end times, as specified in the dataset documentation.
- Flags use corrected UTC where a clock correction is supported by GPS evidence.
- Invalid GPS fixes, including bad checksums and invalid status indicators, are ignored.
- Physical thresholds are screening assumptions and should not be treated as instrument calibration specifications.

## Limitations

- Slow sensor drifts may not be detected; the checker primarily focuses on identifiable steps and abnormal patterns.
- The proposed S04 temperature correction is an estimate and has not been physically validated.
- Some sensor issues require technician inspection and cannot be confirmed using data alone.
- The checker has been tested on the supplied dataset and selected modified test cases.

## Output

The main output is:

`flags.csv`

It contains:

- `station_id`
- `channel`
- `start_utc`
- `end_utc`
- `issue`
- `action`
- `note`

The recommended actions include `exclude`, `correct` and `keep`, depending on the evidence and nature of the detected issue.

## Project files

```text
repo/
│
├── ridgeline_check.py
├── make_report.py
├── flags.csv
├── report.html
├── report.pdf
├── DECISIONS.md
├── README.md
├── requirements.txt
└── .gitignore
```

The original dataset is intentionally excluded from the repository.
