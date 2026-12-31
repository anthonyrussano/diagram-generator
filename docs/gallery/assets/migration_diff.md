# Architecture Diff

## Nodes Added
- jobs
- worker

## Nodes Removed
- None

## Edges Added
- api -> jobs (Queue)
- client -> api (Submit)
- jobs -> worker (Deliver)
- worker -> bucket (Save)

## Edges Removed
- api -> bucket (Save)
- client -> api (Wait for PDF)
