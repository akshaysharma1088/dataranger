# Column renamed or type changed upstream

A schema change in a source system shows up as a column that is suddenly empty, a new column nobody
mapped, or a type that no longer fits. The contract with the source team says they announce a change two
weeks ahead; it does not always happen.

## Rule

A renamed column is never remapped automatically. Raise a change request, confirm with the source team
that the new column carries the same meaning as the old one, and only then update the mapping.

## Column not populated

If a column that is normally filled comes through null for a whole day, treat it as a schema change until
the source team says otherwise.
