"""Isolated station rooms keep the real SQLite path inexpensive to exercise."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from filterfolio.shop import Shop
from filterfolio.shop.samples import SHOW,leaf,model,print_order,reading,shade


class Case(TestCase):
    def setUp(self):
        fast = '/dev/shm' if os.access('/dev/shm',os.W_OK) else None
        root = self.enterContext(TemporaryDirectory(prefix='folio-test-',dir=fast))
        self.root = Path(root)
        self.shop = Shop(self.root)

    def write(self,name,doc):
        path = self.root/name
        path.write_text(json.dumps(doc),encoding='utf-8')
        return str(path)

    def post(self,name,*notes):
        return self.shop.meters.post(SHOW,{'page':name,'readings':list(notes)})
