# Data

The analysis reads two files, which are not included in this repository because participants were not asked to consent to public release of their data:

    data/results_20260101_223957.csv
    data/recording_durations.csv

Both are available from the corresponding author on reasonable request (see the Data Availability Statement of the article). Audio recordings are not shared.

`results_20260101_223957.csv`: 62 rows (one per recording), 97 columns, SHA-256
`90400d410923a81f4f48dbc38d0e0ddfcb270e9294503028a8ac02f24e3f497e`.

| Column | Content |
|---|---|
| `filename` | Recording file name used by the analysis; the leading `DD.MM` gives the scheduled session date from which the mission-day index is computed |
| `filename_AsWritten` | Original file name |
| `subject_ID` | Pseudonymised participant code (AA01 to AA09) |
| 88 eGeMAPS columns | Acoustic parameters from openSMILE, extended Geneva Minimalistic Acoustic Parameter Set (column names as returned by openSMILE) |
| `mel_spec_mean`, `mel_spec_std`, `mel_spec_max`, `mel_spec_min`, `mel_plot_path` | Spectrogram summaries from the extraction step; not used in the analysis |

`recording_durations.csv`: 62 rows, SHA-256 `ecc042e691044532654f80957ff6e293499a8f525a892c43b7e6867ae4190ae0`, columns `filename` (as above) and `duration_s`, the length of each audio file in seconds read from its WAV header (48 kHz, 16-bit PCM).
