# Duplicate payments in the daily load

Owner: Payments data team. Last reviewed March 2026.

## How to recognise it

The row count for a day in PAYMENTS is higher than the control totals from the payment processor, and the
difference is made of payments that appear twice. It usually follows a rerun of the loader or a file that
the processor posted twice.

## Resolution

Remove the duplicates and keep the latest copy of each payment, by transaction id. If the same payment was
re-sent under a new transaction id, match on customer, date, channel and amount and keep one. After the
dedupe, the day must reconcile with the processor's control totals before anyone closes the ticket.

## Who to tell

Post in the payments data channel. If more than one day is affected, tell the finance controller before the
daily close.
