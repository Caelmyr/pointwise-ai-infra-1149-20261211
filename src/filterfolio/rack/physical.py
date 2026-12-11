"""Read and write confirmed equipment and physical glass rows."""
import json
from filterfolio.storage import Hold,dump,token


def mounted(db,exhibit):
    row = db.execute('SELECT pass,colors,charge,spent FROM racks WHERE exhibit=?',(exhibit,)).fetchone()
    if not row:
        raise Hold('exhibit not mounted on local press')
    return {'step':row[0],'shutter':row[1],'charge':row[2],'spent':json.loads(row[3])}


def save(db,exhibit,state):
    db.execute('UPDATE racks SET pass=?,colors=?,charge=?,spent=? WHERE exhibit=?',
               (state['step'],state['shutter'],state['charge'],dump(state['spent']),exhibit))


def panel_pool(db,exhibit):
    return [{'panel':name,'source':mask,'used':receipt} for name,mask,receipt in db.execute(
        'SELECT panel,origin,used FROM panels WHERE exhibit=? ORDER BY panel',(exhibit,))]


def item(db,exhibit,name):
    row = db.execute('SELECT origin,used FROM panels WHERE exhibit=? AND panel=?',(exhibit,token(name))).fetchone()
    if row is None:
        raise Hold('no independent glass scan for that plate')
    return {'panel':name,'source':row[0],'used':row[1]}
