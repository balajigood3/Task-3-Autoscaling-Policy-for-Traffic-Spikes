# Data quality decisions

- Parse timestamps with mixed-offset awareness and normalize to UTC.
- Drop exact duplicate timestamps, keeping the first observation.
- Reindex to the fixed 20,160-minute interval.
- Treat negative request counts as invalid missing values.
- Interpolate missing and invalid points by time, then round to integer.
- Replace the incident-confirmed crawler window with interpolated customer baseline; do not erase unrelated high on-sale traffic.
- Preserve the original raw export unchanged.
