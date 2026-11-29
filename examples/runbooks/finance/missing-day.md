# A day is missing from PAYMENTS

## Symptoms

A partition has no rows at all, or the load failed overnight and the day is absent from the table while the
control totals show the processor sent data.

## What to do

Reload the day from the landing table. The landing table keeps 30 days, so a reload is only possible inside
that window. For an older day, open a request with the processor for a resend; do not copy rows from a
neighbouring day.

## After the reload

Check the row count and amount against the control totals. A backfill that still does not reconcile goes
to the on-call lead.
