import hashlib
import unittest
from fastapi import HTTPException
from src.crud.library_documents import ROOT
from src.routers import resource_library


class ResourceLibraryTest(unittest.TestCase):
    def test_catalog_files_and_pdf_signature(self):
        docs=resource_library.catalog()
        self.assertTrue(docs)
        self.assertEqual(len({d['id'] for d in docs}),len(docs))
        for doc in docs:
            path=ROOT/doc['filename']
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),doc['sha256'])
            if doc['format']=='PDF': self.assertEqual(path.read_bytes()[:5],b'%PDF-')

    def test_file_and_csv_preview_only_allow_catalog_items(self):
        pdf=next(x for x in resource_library.catalog() if x['format']=='PDF')
        csv_doc=next(x for x in resource_library.catalog() if x['format']=='CSV')
        metadata = resource_library.document_metadata(pdf['id'])
        self.assertEqual(metadata['title'], pdf['title'])
        self.assertNotIn('filename', metadata)
        response=resource_library.document_file(pdf['id'])
        self.assertTrue(response.headers['content-type'].startswith('application/pdf'))
        self.assertEqual(len(resource_library.document_preview(csv_doc['id'])['rows']),25)
        with self.assertRaises(HTTPException) as invalid: resource_library.document('not-a-document')
        self.assertEqual(invalid.exception.status_code,404)
        with self.assertRaises(HTTPException) as wrong_type: resource_library.document_preview(pdf['id'])
        self.assertEqual(wrong_type.exception.status_code,400)

    def test_unknown_province_rejected_without_database(self):
        with self.assertRaises(HTTPException) as invalid: resource_library.filings(province='invalid',year=2025)
        self.assertEqual(invalid.exception.status_code,422)


if __name__=='__main__': unittest.main()
