import sys
from backend.app.db import SessionLocal
from backend.app.security import store_setting,setting_value

if len(sys.argv)!=3 or any(value not in ['true','false'] for value in sys.argv[1:]):
    raise SystemExit('Provide the two original boolean flags: sending_enabled global_pause')
with SessionLocal() as db:
    store_setting(db,'sending_enabled',sys.argv[1]=='true')
    store_setting(db,'global_pause',sys.argv[2]=='true')
    db.commit()
    print({'sending_enabled':setting_value(db,'sending_enabled'),'global_pause':setting_value(db,'global_pause')})
