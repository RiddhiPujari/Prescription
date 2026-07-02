These sample outputs were generated from sample_medication_contexts.txt using:

python main.py --file input_transcripts/sample_medication_contexts.txt --no-model

They illustrate the v4 safety behaviour:
- Ibuprofen is a conditional recommendation, not a full prescription.
- Anti-inflammatory medication is a treatment class, not a medicine name.
- No fragments such as anti / infl / ories appear in the clinician-facing report.
