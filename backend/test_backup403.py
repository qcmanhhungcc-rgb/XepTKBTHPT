import sqlite3
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta
from unittest.mock import patch
from collections import namedtuple
from database import connection
from backup403 import snapshot, prune_auto, CORE


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.src = self.root/'source.sqlite3'
        self.dst = self.root/'backup.sqlite3'
        with connection(self.src) as c:
            for table in CORE:
                c.execute(f'CREATE TABLE {table}(id INTEGER PRIMARY KEY)')
            c.execute('INSERT INTO teachers VALUES(1)')
            c.execute('PRAGMA user_version=1')
            c.commit()

    def test_snapshot(self):
        self.assertEqual(snapshot(self.src,self.dst)['teachers'],1)
        with connection(self.dst) as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],1)
        self.assertFalse(list(self.root.glob('.tkb-backup-*')))

    def test_sync_writable_descriptor(self):
        import os
        real_sync = os.fsync
        def sync(fd):
            # A zero-byte write checks access without changing the database.
            os.write(fd, b'')
            real_sync(fd)
        with patch('backup403.os.fsync', side_effect=sync) as mocked:
            self.assertEqual(snapshot(self.src,self.dst)['teachers'],1)
            mocked.assert_called_once()

    def test_interrupt(self):
        def interrupt(): raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt): snapshot(self.src,self.dst,before_publish=interrupt)
        self.assertFalse(self.dst.exists())
        self.assertFalse(list(self.root.glob('.tkb-backup-*')))

    def test_existing_destination(self):
        self.dst.write_bytes(b'old')
        with self.assertRaises(ValueError): snapshot(self.src,self.dst)
        self.assertEqual(self.dst.read_bytes(),b'old')

    def test_replace_interrupt(self):
        self.dst.write_bytes(b'old')
        def interrupt(): raise OSError('simulated')
        with self.assertRaises(OSError): snapshot(self.src,self.dst,replace=True,before_publish=interrupt)
        self.assertEqual(self.dst.read_bytes(),b'old')

    def test_low_disk(self):
        with patch('backup403.shutil.disk_usage',return_value=namedtuple('Usage','free')(0)):
            with self.assertRaises(ValueError): snapshot(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_foreign_key_error(self):
        with connection(self.src) as c:
            c.execute('CREATE TABLE child(id INTEGER REFERENCES teachers(id))')
            c.execute('INSERT INTO child VALUES(2)');c.commit()
        with self.assertRaises(ValueError): snapshot(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_invalid_source(self):
        self.src.write_bytes(b'not sqlite')
        with self.assertRaises(sqlite3.Error): snapshot(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_retention(self):
        now=datetime(2026,12,2,12)
        for i in range(32):
            p=self.root/('edu_auto_'+(now-timedelta(days=i)).strftime('%Y%m%d_%H%M%S')+'_12345678.sqlite3')
            snapshot(self.src,p)
        protected=self.root/'before_restore_20200101.sqlite3';protected.write_bytes(b'keep')
        self.assertEqual(len(prune_auto(self.root,now=now)),2)
        self.assertTrue(protected.exists())
        self.assertEqual(len(list(self.root.glob('edu_auto_*'))),30)

    def test_publish_failure(self):
        with patch('backup403.os.link',side_effect=OSError('simulated')):
            with self.assertRaises(OSError): snapshot(self.src,self.dst)
        self.assertFalse(self.dst.exists())
        self.assertFalse(list(self.root.glob('.tkb-backup-*')))

    def test_wal(self):
        with connection(self.src) as c:
            c.execute('PRAGMA journal_mode=WAL');c.execute('INSERT INTO teachers VALUES(2)');c.commit()
            self.assertEqual(snapshot(self.src,self.dst)['teachers'],2)
        with connection(self.dst) as c: self.assertEqual(c.execute('PRAGMA journal_mode').fetchone()[0],'delete')
