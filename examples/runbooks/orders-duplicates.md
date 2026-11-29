# Duplicate orders

Applies to the ORDERS table only.

## Resolution

Orders can legitimately repeat when a customer reorders. Do not dedupe on customer and amount. Remove a
duplicate only when the order id is repeated, and keep the first copy, because later copies may carry a
changed status.
