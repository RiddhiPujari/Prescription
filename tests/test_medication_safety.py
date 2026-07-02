import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.extractor import extract_record
from app.transcript import load_transcript

class MedicationSafetyTests(unittest.TestCase):
    def _record(self, text: str):
        with tempfile.TemporaryDirectory() as tmp:
            transcript=Path(tmp)/'x.txt'
            transcript.write_text(text,encoding='utf-8')
            return extract_record(transcript.name,load_transcript(transcript),ROOT,None)

    def test_fragment_candidates_do_not_become_medicines(self):
        record=self._record('Dr: You can use anti-inflammatories for pain such as ibuprofen.\n')
        self.assertEqual([m.value for m in record.conditional_medication_recommendations],['Ibuprofen'])
        self.assertEqual([x.value for x in record.treatment_classes],['Anti-inflammatory medication'])
        all_meds=[m.value for m in record.current_medications+record.prescribed_medications+record.conditional_medication_recommendations]
        self.assertNotIn('anti',[x.casefold() for x in all_meds])
        self.assertNotIn('infl',[x.casefold() for x in all_meds])
        self.assertNotIn('ories',[x.casefold() for x in all_meds])

    def test_patient_avodart_is_current_not_new_prescription(self):
        record=self._record('P: I take Avodart.\n')
        self.assertEqual([m.value for m in record.current_medications],['Avodart'])
        self.assertFalse(record.prescribed_medications)

if __name__=='__main__':
    unittest.main()
