import json
from pathlib import Path
from sqlalchemy import select,delete
from backend.app.db import SessionLocal
from backend.app.models import ImportBatch,LoginSession
from backend.app.security import store_setting

with SessionLocal() as db:
    for batch in db.scalars(select(ImportBatch)):
        batch.path='/app/data/imports/'+Path(batch.path).name
    db.execute(delete(LoginSession))
    store_setting(db,'public_base_url','https://moneyfriend.13-140-170-213.sslip.io')
    store_setting(db,'global_pause',True)
    store_setting(db,'sending_enabled',False)
    db.commit()
print('Migrated origin, workbook paths and session state applied; live sending paused.')
