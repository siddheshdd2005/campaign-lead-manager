"""Root-run backup of only Money Friend's database, uploads and encryption environment."""
import os
import sqlite3
import tarfile
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

root = Path('/opt/moneyfriend')
backups = root / 'backups'
backups.mkdir(mode=0o700, exist_ok=True)
os.umask(0o077)
name = 'moneyfriend-backup-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '.tar.gz'
with tempfile.TemporaryDirectory(prefix='moneyfriend-backup-') as temporary:
    snapshot = Path(temporary) / 'monyfriend.db'
    with closing(sqlite3.connect(root / 'data/monyfriend.db')) as source, closing(sqlite3.connect(snapshot)) as target:
        source.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError('Database backup integrity check failed')
        target.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    with tarfile.open(backups / (name + '.partial'), 'w:gz') as archive:
        archive.add(snapshot, arcname='data/monyfriend.db')
        uploads = root / 'data/imports'
        if uploads.exists():
            archive.add(uploads, arcname='data/imports')
        archive.add(root / 'secrets/app.env', arcname='secrets/app.env')
    (backups / (name + '.partial')).rename(backups / name)
for old in sorted(backups.glob('moneyfriend-backup-*.tar.gz'), reverse=True)[7:]:
    old.unlink()
print('Money Friend backup completed:', name)
